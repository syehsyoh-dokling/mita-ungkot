"""Account hierarchy: root (platform), superadmin (one country), end user (fisher).

* root: language-model provider and key, countries, superadmin accounts, platform totals.
* superadmin: their own country's interface languages and default language, its users and activity.
* end user: the fishing app; no admin endpoint is open to it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select

from .. import llm_settings
from ..db import Activity, AppSetting, Country, Mission, TripLog, User, log
from ..integrations.sandcovery import SandboxError, Sandcovery
from ..integrations.wellknown import Wellknown
from ..integrations.wellknown import manifest as wk_manifest
from ..security import hash_password
from .deps import AdminDep, PacksDep, RootDep, SessionDep, SettingsDep

LANGUAGES = {"id": "Bahasa Indonesia", "en": "English"}  # the interface languages that exist today

public = APIRouter(tags=["ui"])
admin = APIRouter(prefix="/admin", tags=["admin"])


# ---------------------------------------------------------------- public: what the interface may show
def _country_view(c: Country) -> dict[str, Any]:
    return {"code": c.code, "name": c.name, "languages": list(c.languages), "default_lang": c.default_lang}


@public.get("/ui-config")
def ui_config(session: SessionDep, country: str = "ID") -> dict[str, Any]:
    row = session.get(Country, country.upper()) or session.get(Country, "ID")
    assert row is not None
    return {**_country_view(row), "available": LANGUAGES}


# ---------------------------------------------------------------- root: language-model provider
class LlmIn(BaseModel):
    provider: str
    base_url: str = Field(max_length=300)
    model: str = Field(min_length=1, max_length=120)
    api_key: str | None = Field(default=None, max_length=400)  # omitted or empty = keep the stored key

    @field_validator("provider")
    @classmethod
    def _known(cls, v: str) -> str:
        if v not in llm_settings.BY_ID:
            raise ValueError("unknown provider")
        return v


@admin.get("/providers")
def providers(_: RootDep) -> list[dict[str, Any]]:
    return [
        {"id": p.id, "name": p.name, "base_url": p.base_url, "models": list(p.models), "needs_key": p.needs_key, "note": p.note}
        for p in llm_settings.PROVIDERS
    ]


@admin.get("/llm")
def get_llm(session: SessionDep, _: RootDep) -> dict[str, Any]:
    return llm_settings.public_view(llm_settings.load(session))


@admin.put("/llm")
def put_llm(body: LlmIn, session: SessionDep, root: RootDep) -> dict[str, Any]:
    if not llm_settings.valid_url(body.base_url):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "the address must start with http:// or https://")
    old = llm_settings.load(session) or {}
    key_enc = llm_settings.encrypt(body.api_key.strip()) if body.api_key and body.api_key.strip() else old.get("api_key", "")
    provider = llm_settings.BY_ID[body.provider]
    if provider.needs_key and not key_enc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "this provider needs an API key")
    changed = (old.get("provider"), old.get("base_url"), old.get("model"), old.get("api_key")) != (body.provider, body.base_url, body.model, key_enc)
    value = {
        "provider": body.provider, "base_url": body.base_url.strip(), "model": body.model.strip(), "api_key": key_enc,
        # a changed setting has not been tested yet
        "tested_at": None if changed else old.get("tested_at"), "test_ok": None if changed else old.get("test_ok"),
        "test_message": None if changed else old.get("test_message"),
    }
    row = session.get(AppSetting, llm_settings.KEY)
    if row is None:
        session.add(AppSetting(key=llm_settings.KEY, value=value, updated_by=root.id))
    else:
        row.value, row.updated_by = value, root.id
    log(session, "llm_save", f"{body.provider}/{body.model}", root.id)
    return llm_settings.public_view(value)


class LlmTest(BaseModel):
    """Test what is typed in the form, or (fields omitted) what is saved."""

    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None


@admin.post("/llm/test")
def test_llm(body: LlmTest, session: SessionDep, root: RootDep) -> dict[str, Any]:
    saved = llm_settings.load(session) or {}
    provider = body.provider or saved.get("provider") or "custom"
    base_url = body.base_url or saved.get("base_url") or ""
    model = body.model or saved.get("model") or ""
    key = body.api_key.strip() if body.api_key and body.api_key.strip() else (llm_settings.decrypt(saved.get("api_key", "")) if saved.get("api_key") else "")
    if provider not in llm_settings.BY_ID:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown provider")
    if llm_settings.BY_ID[provider].needs_key and not key:
        return {"ok": False, "message": "Paste an API key first.", "models": []}
    if not model:
        return {"ok": False, "message": "Choose or type a model name first.", "models": []}
    result = llm_settings.test_connection(provider, base_url, key, model)
    row = session.get(AppSetting, llm_settings.KEY)
    same_as_saved = row is not None and (saved.get("provider"), saved.get("base_url"), saved.get("model")) == (provider, base_url, model) and not body.api_key
    if row is not None and same_as_saved:
        row.value = {**row.value, "tested_at": datetime.now(UTC).isoformat(timespec="seconds"), "test_ok": result["ok"], "test_message": result["message"]}
    log(session, "llm_test", f"{provider}/{model} ok={result['ok']}", root.id)
    return result


@admin.delete("/llm", status_code=status.HTTP_204_NO_CONTENT)
def delete_llm(session: SessionDep, root: RootDep) -> None:
    row = session.get(AppSetting, llm_settings.KEY)
    if row is not None:
        session.delete(row)
    log(session, "llm_delete", "", root.id)


# ---------------------------------------------------------------- countries
class SuperadminIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class CountryIn(BaseModel):
    code: str = Field(min_length=2, max_length=2)
    name: str = Field(min_length=1, max_length=80)
    languages: list[str] = Field(min_length=1)
    default_lang: str
    superadmin: SuperadminIn | None = None


class CountryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    languages: list[str] | None = Field(default=None, min_length=1)
    default_lang: str | None = None


def _check_languages(languages: list[str], default: str) -> None:
    if any(lang not in LANGUAGES for lang in languages):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"supported languages: {sorted(LANGUAGES)}")
    if default not in languages:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "the default language must be one of the enabled languages")


def _counts(session: SessionDep, code: str) -> dict[str, int]:
    rows = dict(session.execute(select(User.role, func.count()).where(User.country == code).group_by(User.role)).all())
    return {"endusers": rows.get("enduser", 0), "superadmins": rows.get("superadmin", 0)}


@admin.get("/countries")
def list_countries(session: SessionDep, user: AdminDep) -> list[dict[str, Any]]:
    rows = session.scalars(select(Country).order_by(Country.code)).all()
    if user.role == "superadmin":
        rows = [c for c in rows if c.code == user.country]
    return [{**_country_view(c), **_counts(session, c.code)} for c in rows]


@admin.post("/countries", status_code=status.HTTP_201_CREATED)
def create_country(body: CountryIn, session: SessionDep, root: RootDep) -> dict[str, Any]:
    code = body.code.upper()
    if not code.isalpha():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "use a two-letter country code")
    if session.get(Country, code):
        raise HTTPException(status.HTTP_409_CONFLICT, "country already exists")
    _check_languages(body.languages, body.default_lang)
    country = Country(code=code, name=body.name.strip(), languages=body.languages, default_lang=body.default_lang)
    session.add(country)
    if body.superadmin:
        _new_superadmin(session, body.superadmin, code, root)
    log(session, "country_create", code, root.id)
    session.flush()
    return {**_country_view(country), **_counts(session, code)}


@admin.patch("/countries/{code}")
def patch_country(code: str, body: CountryPatch, session: SessionDep, user: AdminDep) -> dict[str, Any]:
    code = code.upper()
    if user.role == "superadmin" and user.country != code:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "you administer another country")
    country = session.get(Country, code)
    if country is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "country not found")
    if body.name is not None:
        if user.role != "root":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "only root can rename a country")
        country.name = body.name.strip()
    languages = body.languages if body.languages is not None else list(country.languages)
    default = body.default_lang if body.default_lang is not None else country.default_lang
    _check_languages(languages, default)
    country.languages, country.default_lang = languages, default
    log(session, "country_update", f"{code} {languages} default={default}", user.id)
    return {**_country_view(country), **_counts(session, code)}


# ---------------------------------------------------------------- superadmin accounts
def _new_superadmin(session: SessionDep, body: SuperadminIn, country: str, root: User) -> User:
    email = body.email.lower()
    if session.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "email already registered")
    user = User(email=email, name=body.name.strip(), password_hash=hash_password(body.password), role="superadmin", country=country)
    session.add(user)
    log(session, "superadmin_create", f"{email} {country}", root.id)
    return user


@admin.post("/countries/{code}/superadmin", status_code=status.HTTP_201_CREATED)
def add_superadmin(code: str, body: SuperadminIn, session: SessionDep, root: RootDep) -> dict[str, Any]:
    code = code.upper()
    if session.get(Country, code) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "country not found")
    user = _new_superadmin(session, body, code, root)
    session.flush()
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role, "country": user.country}


@admin.get("/users")
def list_users(session: SessionDep, user: AdminDep, country: Annotated[str | None, Query()] = None) -> list[dict[str, Any]]:
    stmt = select(User).order_by(User.created_at.desc()).limit(200)
    scope = user.country if user.role == "superadmin" else (country.upper() if country else None)
    if scope:
        stmt = stmt.where(User.country == scope)
    if user.role == "superadmin":
        stmt = stmt.where(User.role == "enduser")
    out = []
    for u in session.scalars(stmt):
        trips = session.scalar(select(func.count()).select_from(TripLog).where(TripLog.owner_id == u.id)) or 0
        missions = session.scalar(select(func.count()).select_from(Mission).where(Mission.owner_id == u.id)) or 0
        out.append({"id": u.id, "name": u.name, "email": u.email, "role": u.role, "country": u.country,
                    "created_at": u.created_at.isoformat(), "missions": missions, "trip_events": trips})
    return out


# ---------------------------------------------------------------- dashboards
@admin.get("/overview")
def overview(session: SessionDep, user: AdminDep, packs: PacksDep, country: Annotated[str | None, Query()] = None) -> dict[str, Any]:
    scope = user.country if user.role == "superadmin" else (country.upper() if country else None)
    users = select(User.id).where(User.country == scope) if scope else select(User.id)
    by_role = dict(session.execute(select(User.role, func.count()).where(User.id.in_(users)).group_by(User.role)).all())
    n_missions = session.scalar(select(func.count()).select_from(Mission).where(Mission.owner_id.in_(users))) or 0
    n_trips = session.scalar(select(func.count()).select_from(TripLog).where(TripLog.owner_id.in_(users))) or 0
    stmt = select(Activity).order_by(Activity.at.desc()).limit(15)
    if scope:
        stmt = stmt.where(Activity.user_id.in_(users))
    recent = [{"at": a.at.isoformat(), "action": a.action, "detail": a.detail} for a in session.scalars(stmt)]
    data = []
    for name in packs.names():
        pack = packs.get(name)
        layers = {k: v.get("status") for k, v in pack.summary(datetime.now(UTC)).get("layers", {}).items()}
        data.append({"pack": name, "built_at": pack.manifest.get("built_at"), "layers": layers})
    llm = llm_settings.public_view(llm_settings.load(session))
    return {
        "scope": scope or "all", "role": user.role,
        "users": {"enduser": by_role.get("enduser", 0), "superadmin": by_role.get("superadmin", 0), "root": by_role.get("root", 0)},
        "missions": n_missions, "trip_events": n_trips, "recent": recent, "packs": data,
        "llm": {"configured": llm["configured"], "provider": llm.get("provider"), "model": llm.get("model"), "test_ok": llm.get("test_ok")},
    }


# ---------------------------------------------------------------- root: outside services (Wellknown, Sandcovery)
@admin.get("/integrations")
def integrations_status(_: RootDep, settings: SettingsDep) -> dict[str, Any]:
    """Which outside services are configured and switched on. Keys are never returned."""
    return {
        "wellknown": {"configured": bool(settings.wellknown_api_key), "in_every_question": settings.wellknown_discovery, "role": "find live data tools; publish our MCP"},
        "sandcovery": {"configured": bool(settings.sandcovery_api_key), "in_every_question": settings.sandbox_verify, "role": "third cross-check in an isolated sandbox"},
        "mcp_url": f"{settings.public_base_url.rstrip('/')}/mcp",
    }


@admin.post("/integrations/wellknown/discover")
def wellknown_discover(_: RootDep, settings: SettingsDep) -> dict[str, Any]:
    return Wellknown(settings.wellknown_api_key, settings.wellknown_base_url).discover()


@admin.post("/integrations/wellknown/publish")
def wellknown_publish(session: SessionDep, root: RootDep, settings: SettingsDep) -> dict[str, Any]:
    """List our MCP server in the public registry. Only root can do this, and it is a deliberate click."""
    result = Wellknown(settings.wellknown_api_key, settings.wellknown_base_url).submit(wk_manifest(settings.public_base_url))
    log(session, "wellknown_publish", result.get("status", ""), user_id=root.id)
    session.commit()
    return result


@admin.post("/integrations/sandcovery/test")
def sandcovery_test(_: RootDep, settings: SettingsDep) -> dict[str, Any]:
    """Create a sandbox, run one harmless command, destroy it."""
    try:
        res = Sandcovery(settings.sandcovery_api_key, settings.sandcovery_base_url).run("echo mitaungkot-sandbox-ok", ttl_seconds=60, timeout_seconds=10)
    except SandboxError as exc:
        return {"status": "unavailable", "reason": str(exc)}
    return {"status": "ok" if res.exit_code == 0 else "failed", "sandbox_id": res.sandbox_id, "provider": res.provider, "stdout": res.stdout.strip()}
