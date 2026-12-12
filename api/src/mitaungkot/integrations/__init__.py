"""Optional outside services. Each client is small, timeout-bound and never decides an answer."""

from __future__ import annotations

from ..config import Settings
from .sandcovery import Sandcovery
from .wellknown import Wellknown


def from_settings(settings: Settings) -> tuple[Wellknown | None, Sandcovery | None]:
    """The clients a trip question should use right now: none unless the operator switched them on."""
    wk = Wellknown(settings.wellknown_api_key, settings.wellknown_base_url) if settings.wellknown_discovery else None
    sb = Sandcovery(settings.sandcovery_api_key, settings.sandcovery_base_url) if settings.sandbox_verify else None
    return wk, sb
