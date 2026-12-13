"""Questions in plain words, answered only from the week's computed outlook.

A configured language model words the answer; it is shown only if every number in it comes from the outlook and it
promises nothing. Otherwise the fixed wording below answers from the same figures.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date
from typing import Any

import httpx

logger = logging.getLogger("mitaungkot.ask")

FORBIDDEN = ("pasti aman", "dijamin", "pasti dapat", "guaranteed", "definitely safe", "for sure")
#: numbers spelled out would slip past the digit check
SPELLED = (" koma ", " point ")
DAY_NAMES = {
    "id": ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}
VERDICT = {"go": {"id": "layak berangkat", "en": "fit to go"}, "no_go": {"id": "tunda", "en": "postpone"}, "unknown": {"id": "belum bisa dipastikan", "en": "cannot be confirmed"}}

STORM = {"id": ", waspada badai petir", "en": ", watch for thunderstorms"}

WHEN = {"id": ("hari ini", "besok"), "en": ("today", "tomorrow")}


def facts(outlook: dict[str, Any], lang: str, fish_names: dict[str, str]) -> list[dict[str, Any]]:
    """The outlook boiled down to what an answer may use."""
    out = []
    for index, day in enumerate(outlook["days"]):
        d = date.fromisoformat(day["date"])
        weather = day["weather"] or {}
        out.append({
            "day": f"{DAY_NAMES[lang][d.weekday()]} {d.day}/{d.month}",
            **({"when": WHEN[lang][index]} if index < 2 else {}),
            "verdict": VERDICT[day["verdict"]][lang] + (STORM[lang] if day.get("storm") else ""),
            "max_wave_m": weather.get("max_wave_m"), "max_wind_ms": weather.get("max_wind_ms"), "rain_mm": weather.get("rain_mm"),
            "spots": [{"fish": [fish_names.get(s, s) for s in spot["species"]], "distance_km": spot["distance_km"], "fuel_l": spot["fuel_required_l"]} for spot in day["spots"]],
        })
    return out


def _numbers(text: str) -> set[float]:
    return {round(float(n.replace(",", ".")), 1) for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def check(answer: str, context: str) -> bool:
    lowered = answer.lower()
    if not answer.strip() or len(answer) > 900 or any(w in lowered for w in FORBIDDEN + SPELLED):
        return False
    known = _numbers(context)
    known |= {float(round(v)) for v in known}
    return _numbers(answer) <= known


def fallback(question: str, items: list[dict[str, Any]], best: str | None, lang: str) -> str:
    """Today, then the best day of the week, in fixed sentences."""
    if not items:
        return "Data belum tersedia untuk lokasi ini." if lang == "id" else "No data is available for this location yet."

    def line(item: dict[str, Any]) -> str:
        sea = []
        if item["max_wave_m"] is not None:
            sea.append(f"gelombang sampai {item['max_wave_m']} m" if lang == "id" else f"waves up to {item['max_wave_m']} m")
        if item["max_wind_ms"] is not None:
            sea.append(f"angin sampai {item['max_wind_ms']} m/detik" if lang == "id" else f"wind up to {item['max_wind_ms']} m/s")
        fish = sorted({f for spot in item["spots"] for f in spot["fish"]})
        tail = ""
        if fish:
            tail = (" Ikan yang mungkin: " if lang == "id" else " Likely fish: ") + ", ".join(fish[:4]) + "."
        return f"{item['day']}: {item['verdict']}" + (f" ({', '.join(sea)})" if sea else "") + "." + tail

    asked_tomorrow = len(items) > 1 and any(w in question.lower() for w in ("besok", "tomorrow"))
    parts = [line(items[1 if asked_tomorrow else 0])]
    top = next((i for i in items if i["day"] == best), None)
    if top and top is not items[0]:
        parts.append(("Hari terbaik minggu ini. " if lang == "id" else "Best day this week. ") + line(top))
    elif not best:
        parts.append("Belum ada hari yang layak dalam prakiraan minggu ini." if lang == "id" else "No day in this week's forecast is fit to go.")
    parts.append("Ikuti peringatan resmi dan keputusan nakhoda." if lang == "id" else "Follow official warnings and the skipper's judgement.")
    return " ".join(parts)


def answer(question: str, outlook: dict[str, Any], lang: str, fish_names: dict[str, str], model: Any, client: httpx.Client | None = None) -> dict[str, Any]:
    items = facts(outlook, lang, fish_names)
    best_index = next((i for i, d in enumerate(outlook["days"]) if d["date"] == outlook["best_date"]), None)
    best = items[best_index]["day"] if best_index is not None else None
    if hasattr(model, "endpoint"):  # an OpenAI-compatible model is configured
        context = json.dumps({"best_day": best, "days": items}, ensure_ascii=False)
        language = "Indonesian" if lang == "id" else "English"
        prompt = (
            f"You help a small-boat fisher. Answer in {language}, in at most 4 short sentences of plain words.\n"
            "Use only the DATA below. Do not add numbers, places or fish that are not in it. Never promise safety or a catch. Write numbers with digits, exactly as in DATA. "
            "Answer the question directly in the first sentence: name the day, whether it is fit to go, its wave height (max_wave_m) and which fish. "
            "DATA.days lists the coming days in order; the field 'when' marks today and tomorrow. "
            "If asked who or what you are, say you are Mita Ungkot, a fishing-trip assistant whose numbers come from a scientific engine and marine data, then give the best day in one sentence. "
            "If the question is about something else than these days, the sea or these fish, say plainly that you only know the sea conditions and likely fish for these days.\n\n"
            f"DATA:\n{context}\n\nQUESTION: {question}"
        )
        http = client or httpx.Client(timeout=25.0)
        try:
            # the primary model first, then the fallbacks (a hosted model can be down for hours)
            for name in (model.model, *getattr(model, "fallbacks", ())):
                try:
                    response = http.post(
                        model.endpoint, headers={"Authorization": f"Bearer {model.api_key}", **model.extra_headers},
                        json={"model": name, "temperature": 0, "max_tokens": 500, "messages": [{"role": "user", "content": prompt}]},
                    )
                    response.raise_for_status()
                    text = (response.json()["choices"][0]["message"]["content"] or "").strip().replace("**", "")
                except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
                    logger.warning("ask: model %s failed: %s", name, type(exc).__name__)
                    continue
                if text and check(text, context + " " + question):
                    return {"answer": text, "source": "model", "model": name}
                logger.info("ask: answer of %s rejected by the check", name)
        finally:
            if client is None:
                http.close()
    return {"answer": fallback(question, items, best, lang), "source": "rules", "model": None}
