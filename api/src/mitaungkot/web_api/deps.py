"""Shared FastAPI dependencies: settings, pack registry, model selection, auth."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .. import llm_settings
from ..config import Settings, get_settings
from ..db import User, get_session
from ..engine.pack import Pack, PackError
from ..harness.models import Model, OpenAICompatModel, template_model
from ..security import decode_token

_bearer = HTTPBearer(auto_error=False)
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class PackRegistry:
    """Loads packs lazily from ``packs_dir`` and keeps them for the process lifetime."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._packs: dict[str, Pack] = {}

    def names(self) -> list[str]:
        root = self.settings.packs_dir
        return sorted(p.name for p in root.iterdir() if (p / "manifest.json").is_file() and not p.name.startswith(".")) if root.is_dir() else []

    def get(self, name: str | None = None) -> Pack:
        name = name or self.settings.default_pack
        if name not in self.names():
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown pack {name!r}; available: {self.names()}")
        if name not in self._packs:
            try:
                self._packs[name] = Pack(self.settings.packs_dir / name)
            except PackError as exc:
                raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, str(exc)) from exc
        return self._packs[name]

    def reload(self, name: str) -> None:
        """Drop the cached pack (and its derived fields) so the next request reads the new files."""
        self._packs.pop(name, None)


@lru_cache
def _registry(packs_dir: str, default_pack: str) -> PackRegistry:
    return PackRegistry(get_settings())


def packs(settings: SettingsDep) -> PackRegistry:
    return _registry(str(settings.packs_dir), settings.default_pack)


PacksDep = Annotated[PackRegistry, Depends(packs)]


def language_model(settings: SettingsDep, session: SessionDep) -> Model:
    config = llm_settings.load(session)  # the root account's choice wins over environment variables
    fallbacks = tuple(m.strip() for m in settings.llm_fallback_models.split(",") if m.strip())
    if config:
        # the fallback names belong to the configured provider: use them only with that same provider
        same = config.get("base_url", "").rstrip("/") == settings.llm_base_url.rstrip("/")
        chosen = llm_settings.runtime_model(config, fallbacks if same else ())
        if chosen is not None:
            return chosen
    if settings.llm_enabled:
        return OpenAICompatModel(settings.llm_base_url, settings.llm_api_key, settings.llm_model,
                                 fallbacks=fallbacks)
    return template_model


ModelDep = Annotated[Model, Depends(language_model)]


def current_user_optional(
    session: SessionDep, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User | None:
    if creds is None:
        return None
    user_id = decode_token(creds.credentials)
    return session.get(User, user_id) if user_id else None


def current_user(user: Annotated[User | None, Depends(current_user_optional)]) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "sign in required", headers={"WWW-Authenticate": "Bearer"})
    return user


UserDep = Annotated[User, Depends(current_user)]


def require_root(user: UserDep) -> User:
    if user.role != "root":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "root account required")
    return user


def require_admin(user: UserDep) -> User:
    """Root or superadmin."""
    if user.role not in {"root", "superadmin"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "administrator account required")
    return user


RootDep = Annotated[User, Depends(require_root)]
AdminDep = Annotated[User, Depends(require_admin)]


def utcnow() -> datetime:
    return datetime.now(UTC)
