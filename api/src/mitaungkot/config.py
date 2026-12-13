"""Runtime settings, read from environment variables prefixed ``MITA_``."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MITA_", env_file=".env", extra="ignore", populate_by_name=True)

    packs_dir: Path = REPO_ROOT / "data" / "packs"
    default_pack: str = "id-aceh"
    database_url: str = f"sqlite:///{REPO_ROOT / 'data' / 'mitaungkot.sqlite'}"
    packages_dir: Path = REPO_ROOT / "data" / "packages"
    ephemeris_dir: Path = REPO_ROOT / "data" / "ephemeris"
    secret_key: str = "dev-only-change-me-dev-only-change-me"
    token_ttl_hours: int = 24 * 7
    cors_origins: list[str] = ["*"]  # public API: credentials are headers, not cookies, so any origin may call it
    web_dist: Path = REPO_ROOT / "web" / "dist"

    # Optional OpenAI-compatible model that words the verified answer (never decides it).
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_fallback_models: str = "nvidia/nemotron-3-ultra-550b-a55b"  # comma separated

    bmkg_origin: str = "https://dataweb.bmkg.go.id/maritim/fisp/"
    bmkg_sync_interval_sec: int = 0  # 0 disables the background refresh

    # Satellite / forecast connectors: refresh every installed pack on this interval (0 = off).
    refresh_interval_sec: int = 0
    refresh_first_delay_sec: int = 30

    # Wellknown (agent/tool registry) and Sandcovery (ephemeral sandboxes). Both are optional and never decide an answer.
    wellknown_api_key: str = Field("", validation_alias=AliasChoices("WELLKNOWN_API_KEY", "MITA_WELLKNOWN_API_KEY"))
    wellknown_base_url: str = "https://wellknown.network/api/v1"
    wellknown_discovery: bool = False  # add a "connect" step to every trip question
    sandcovery_api_key: str = Field("", validation_alias=AliasChoices("SANDCOVERY_API_KEY", "MITA_SANDCOVERY_API_KEY"))
    sandcovery_base_url: str = "https://www.sandcovery.com/api/v1"
    sandbox_verify: bool = False  # run the third, sandboxed cross-check on every trip question
    # Live tropical cyclones (GDACS). An active storm this close stops a trip; an empty URL switches the check off.
    storm_feed_url: str = "https://www.gdacs.org/xml/rss_tc_7d.xml"
    storm_radius_km: float = 400.0
    allow_as_of: bool = False  # honour the `as_of` test clock in requests; never on a public server

    public_base_url: str = "https://mitaungkot.muwahid.org"

    # Backups of the SQLite file (0 = off) and the long-history baseline store.
    backup_dir: Path | None = None  # default: a backups/ folder next to the database
    backup_interval_sec: int = 0
    backup_first_delay_sec: int = 300
    backup_keep: int = 14
    baseline_dir: Path | None = None  # default: baseline/ next to the packs folder
    baseline_refresh_interval_sec: int = 0

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()
