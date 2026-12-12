"""Consistent, compressed backups of the SQLite database, on a schedule and on demand.

Uses SQLite's online backup API, so a backup taken while the app is serving is still a valid database (a plain file copy
of a WAL database is not). Each file is verified with ``PRAGMA integrity_check`` before it is kept. The newest
``backup_keep`` files stay; older ones are removed. Copies on the same disk protect against mistakes and bad deploys, not
against losing the disk: pull one off the box with ``deploy/boxlite/pull_backup.py``.
"""

from __future__ import annotations

import asyncio
import gzip
import logging
import shutil
import sqlite3
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.engine import make_url

from .config import Settings, get_settings

log = logging.getLogger("mitaungkot.backup")
PREFIX = "mitaungkot-"
SUFFIX = ".sqlite.gz"


class BackupError(RuntimeError):
    pass


def db_path(settings: Settings) -> Path:
    url = make_url(settings.database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise BackupError("automatic backups cover SQLite only; a hosted Postgres has its own backups")
    return Path(url.database)


def backup_dir(settings: Settings) -> Path:
    return settings.backup_dir or db_path(settings).parent / "backups"


def create_backup(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    src_path = db_path(settings)
    if not src_path.is_file():
        raise BackupError(f"database file not found: {src_path}")
    target_dir = backup_dir(settings)
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    target = target_dir / f"{PREFIX}{stamp}{SUFFIX}"
    with tempfile.TemporaryDirectory(dir=target_dir) as tmp:
        raw = Path(tmp) / "snapshot.sqlite"
        src = sqlite3.connect(src_path)
        dst = sqlite3.connect(raw)
        try:
            src.backup(dst)
            check = dst.execute("PRAGMA integrity_check").fetchone()[0]
            tables = dst.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        finally:
            dst.close()
            src.close()
        if check != "ok":
            raise BackupError(f"backup failed its integrity check: {check}")
        part = target.with_suffix(target.suffix + ".part")
        with raw.open("rb") as fin, gzip.open(part, "wb", compresslevel=6) as fout:
            shutil.copyfileobj(fin, fout)
        part.replace(target)
    removed = prune(target_dir, settings.backup_keep)
    log.info("backup %s (%d KiB), %d tables, removed %d old", target.name, target.stat().st_size // 1024, tables, len(removed))
    return {"name": target.name, "bytes": target.stat().st_size, "tables": tables, "integrity": check, "removed": removed}


def prune(directory: Path, keep: int) -> list[str]:
    files = sorted(directory.glob(f"{PREFIX}*{SUFFIX}"))
    old = files[: max(0, len(files) - max(1, keep))]
    for f in old:
        f.unlink(missing_ok=True)
    return [f.name for f in old]


def list_backups(settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    directory = backup_dir(settings)
    if not directory.is_dir():
        return []
    return [
        {"name": f.name, "bytes": f.stat().st_size, "created_at": datetime.fromtimestamp(f.stat().st_mtime, UTC).isoformat(timespec="seconds")}
        for f in sorted(directory.glob(f"{PREFIX}*{SUFFIX}"), reverse=True)
    ]


def backup_path(name: str, settings: Settings | None = None) -> Path:
    settings = settings or get_settings()
    if not (name.startswith(PREFIX) and name.endswith(SUFFIX)) or "/" in name or "\\" in name:
        raise BackupError("not a backup file name")
    path = backup_dir(settings) / name
    if not path.is_file():
        raise BackupError("no such backup")
    return path


def restore_to(name_or_path: str | Path, target: Path) -> Path:
    """Write a verified copy of a backup to ``target`` (stop the app first; the target must not be in use)."""
    source = Path(name_or_path)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "restored.sqlite"
        with gzip.open(source, "rb") as fin, raw.open("wb") as fout:
            shutil.copyfileobj(fin, fout)
        conn = sqlite3.connect(raw)
        try:
            check = conn.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            conn.close()
        if check != "ok":
            raise BackupError(f"backup is damaged: {check}")
        target.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("-wal", "-shm"):
            Path(str(target) + suffix).unlink(missing_ok=True)
        shutil.copyfile(raw, target)
    return target


async def scheduler() -> None:
    settings = get_settings()
    if settings.backup_interval_sec <= 0:
        return
    await asyncio.sleep(settings.backup_first_delay_sec)
    while True:
        try:
            await asyncio.to_thread(create_backup, settings)
        except Exception:  # noqa: BLE001 - a failed backup is logged, never fatal
            log.exception("scheduled backup failed")
        await asyncio.sleep(settings.backup_interval_sec)
