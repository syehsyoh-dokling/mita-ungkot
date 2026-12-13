"""Relational storage (SQLAlchemy 2.0). SQLite locally, any SQLAlchemy URL in the cloud."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    TypeDecorator,
    create_engine,
    event,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from .config import get_settings


def _now() -> datetime:
    return datetime.now(UTC)


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


class Base(DeclarativeBase):
    pass


class UtcDateTime(TypeDecorator):
    """A timestamp kept in UTC. SQLite drops the offset, so without this a browser reads UTC as local time."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(UTC) if value is not None and value.tzinfo else value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: _id("usr"))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(200))
    # "root" (platform owner), "superadmin" (one country), "enduser" (fisher, the Android app)
    role: Mapped[str] = mapped_column(String(12), default="enduser", server_default="enduser", index=True)
    country: Mapped[str | None] = mapped_column(String(2), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)
    missions: Mapped[list[Mission]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    trips: Mapped[list[TripLog]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Country(Base):
    """A country workspace: which interface languages its users see, and which one is the default."""

    __tablename__ = "countries"
    code: Mapped[str] = mapped_column(String(2), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    languages: Mapped[list[str]] = mapped_column(JSON)
    default_lang: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)


class AppSetting(Base):
    """Platform-wide settings only the root account can change (the language-model provider, for one)."""

    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(48), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, onupdate=_now)
    updated_by: Mapped[str | None] = mapped_column(String(32), nullable=True)


class Mission(Base):
    """A saved trip plan: the request plus the latest verified outcome."""

    __tablename__ = "missions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: _id("mis"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    pack: Mapped[str] = mapped_column(String(64))
    request: Mapped[dict[str, Any]] = mapped_column(JSON)
    outcome: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    package_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, onupdate=_now)
    owner: Mapped[User] = relationship(back_populates="missions")


class TripLog(Base):
    """A catch or event record written on the boat and synced later (idempotent by client id)."""

    __tablename__ = "trip_logs"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    mission_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    kind: Mapped[str] = mapped_column(String(24))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    recorded_at: Mapped[datetime] = mapped_column(UtcDateTime)
    synced_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)
    owner: Mapped[User] = relationship(back_populates="trips")


class MarineSnapshot(Base):
    """An official-source payload stored verbatim with provenance (hash, URL, fetch time)."""

    __tablename__ = "marine_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    product: Mapped[str] = mapped_column(String(48), index=True)
    region_code: Mapped[str] = mapped_column(String(32), index=True)
    source_url: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    payload: Mapped[Any] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, index=True)


class Activity(Base):
    __tablename__ = "activity"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, index=True)
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(48))
    detail: Mapped[str] = mapped_column(String(300), default="")


_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None


def init_engine(url: str | None = None) -> Engine:
    """(Re)create the engine and tables. Tests pass an in-memory or temp URL."""
    global _engine, _factory
    url = url or get_settings().database_url
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    _engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):

        @event.listens_for(_engine, "connect")
        def _pragma(dbapi_conn: Any, _: Any) -> None:  # pragma: no cover - driver hook
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

    Base.metadata.create_all(_engine)
    _migrate(_engine)
    _factory = sessionmaker(_engine, expire_on_commit=False)
    with _factory() as session:
        if session.get(Country, "ID") is None:
            session.add(Country(code="ID", name="Indonesia", languages=["id", "en"], default_lang="id"))
            session.commit()
    return _engine


def _migrate(engine: Engine) -> None:
    """Add the role and country columns to a users table created before accounts had roles."""
    from sqlalchemy import inspect, text

    columns = {c["name"] for c in inspect(engine).get_columns("users")}
    with engine.begin() as conn:
        if "role" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(12) NOT NULL DEFAULT 'enduser'"))
        if "country" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN country VARCHAR(2)"))


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, committed on success."""
    if _factory is None:
        init_engine()
    assert _factory is not None
    with _factory() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def session_scope() -> Session:
    """A standalone session for background jobs and the MCP server (caller closes it)."""
    if _factory is None:
        init_engine()
    assert _factory is not None
    return _factory()


def log(session: Session, action: str, detail: str = "", user_id: str | None = None) -> None:
    session.add(Activity(action=action, detail=detail[:300], user_id=user_id))


class ApiKey(Base):
    """A key issued by the root account to an outside developer or app. Only a hash is stored."""

    __tablename__ = "api_keys"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: _id("key"))
    name: Mapped[str] = mapped_column(String(80))
    prefix: Mapped[str] = mapped_column(String(12))  # shown in lists so a key can be recognised, never enough to use it
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    rate_per_min: Mapped[int] = mapped_column(Integer, default=120)
    created_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)
    last_used_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    calls: Mapped[int] = mapped_column(Integer, default=0)


class AdviceArchive(Base):
    """Every trip question and its verified outcome, kept as an archive and as a corpus for analysis.

    The compact columns answer most questions; ``outcome_gz`` holds the full outcome (evidence, receipts, trace)
    so any answer can be re-examined later.
    """

    __tablename__ = "advice_archive"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: _id("adv"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now, index=True)
    source: Mapped[str] = mapped_column(String(12), index=True)  # web, api, mcp, mission
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    country: Mapped[str | None] = mapped_column(String(2), nullable=True, index=True)
    api_key_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    pack: Mapped[str] = mapped_column(String(64), index=True)
    request: Mapped[dict[str, Any]] = mapped_column(JSON)  # origin rounded to ~100 m
    status: Mapped[str] = mapped_column(String(12), index=True)  # answered / refused
    decision: Mapped[str | None] = mapped_column(String(8), nullable=True, index=True)  # go / no_go
    zone_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    model: Mapped[str] = mapped_column(String(24))
    confidence: Mapped[str | None] = mapped_column(String(8), nullable=True)
    verification: Mapped[dict[str, Any]] = mapped_column(JSON)  # status and receipt counts
    data_state: Mapped[dict[str, Any]] = mapped_column(JSON)  # age and status of each data layer at the time
    evidence_sha256: Mapped[str] = mapped_column(String(64))
    outcome_gz: Mapped[bytes] = mapped_column(LargeBinary)


class ContextNote(Base):
    """What the person knew that the data did not: a note and tags attached to an archived answer or a mission."""

    __tablename__ = "context_notes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: _id("ctx"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    advice_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    mission_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    text: Mapped[str] = mapped_column(String(2000))
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)


class BaselineMeta(Base):
    """What a stored long-history baseline covers: grid axes, years, source and licence."""

    __tablename__ = "baseline_meta"
    pack: Mapped[str] = mapped_column(String(64), primary_key=True)
    variable: Mapped[str] = mapped_column(String(32), primary_key=True)
    meta: Mapped[dict[str, Any]] = mapped_column(JSON)


class BaselineStat(Base):
    """One week of the year for one variable: mean, std, 10/50/90th percentile and sample count per grid cell."""

    __tablename__ = "baseline_stats"
    pack: Mapped[str] = mapped_column(String(64), primary_key=True)
    variable: Mapped[str] = mapped_column(String(32), primary_key=True)
    week: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)
