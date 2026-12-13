"""Request -> evidence -> model -> harness loop with bounded retries and an honest refusal.

One first attempt plus ``max_retries`` retries. If every attempt fails verification the user gets a
refusal composed from engine evidence and the failed checks, never from unverified model text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..engine.advisor import build_evidence
from ..engine.pack import Pack
from ..engines import crosscheck
from ..i18n import Lang, check_text, text
from .checks import verify
from .models import Model, template_model


@dataclass
class Outcome:
    status: str  # "answered" | "refused"
    answer: dict[str, Any] | None
    evidence: dict[str, Any]
    attempts: list[dict[str, Any]] = field(default_factory=list)
    refusal: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "answer": self.answer,
            "refusal": self.refusal,
            "attempts": self.attempts,
            "evidence": self.evidence,
        }


def _refusal(evidence: dict[str, Any], attempts: list[dict[str, Any]], lang: Lang) -> dict[str, Any]:
    failed: list[str] = []
    for attempt in attempts:
        for failure in attempt["failures"]:
            if failure["check"] not in failed:
                failed.append(failure["check"])
    reasons = [b["message"] for b in evidence.get("blockers", [])]
    reasons.append(text("refused_attempts", lang, n=len(attempts), checks="; ".join(check_text(c, lang) for c in failed)))
    return {
        "message": text("refused", lang),
        "reasons": reasons,
        "failed_checks": failed,
        "blocker_codes": [b["code"] for b in evidence.get("blockers", [])],
    }


def run(
    request: dict[str, Any],
    pack: Pack,
    model: Model,
    now: datetime | None = None,
    max_retries: int = 2,
    lang: Lang = "id",
    official_warning: bool = False,
    evidence: dict[str, Any] | None = None,
) -> Outcome:
    """Pass ``evidence`` (already cross-checked) to reuse it, as the orchestrator does between retries."""
    if evidence is None:
        evidence = build_evidence(pack, request, now, lang=lang, official_warning=official_warning)
        evidence["verification"] = crosscheck.run(evidence)  # independent engines re-derive the numbers
    attempts: list[dict[str, Any]] = []
    feedback: list[dict[str, str]] = []
    for number in range(1, max_retries + 2):
        try:
            raw = model(request, evidence, feedback)
        except Exception as exc:  # noqa: BLE001 - a crashing model is a failed attempt, not a crash
            failures = [{"check": "model_error", "message": f"{type(exc).__name__}: {exc}"}]
            attempts.append({"attempt": number, "answer": None, "failures": failures})
            feedback = failures
            # the hosted model is slow or down: word the same verified numbers with the fixed template at once
            # rather than make a fisher wait through another full model timeout
            model = template_model
            continue
        answer, failed = verify(raw, evidence)
        failures = [f.as_dict() for f in failed]
        attempts.append({"attempt": number, "answer": raw, "failures": failures})
        if not failures and answer is not None:
            return Outcome("answered", answer.model_dump(), evidence, attempts)
        feedback = failures
    return Outcome("refused", None, evidence, attempts, _refusal(evidence, attempts, lang))
