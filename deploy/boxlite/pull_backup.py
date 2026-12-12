"""Copy the newest database backup off the box, so losing the box's disk does not lose the accounts and the archive.

    MITA_BASE_URL=https://mitaungkot.muwahid.org MITA_ROOT_EMAIL=... MITA_ROOT_PASSWORD=... \\
        python deploy/boxlite/pull_backup.py [OUTPUT_DIR]

Takes a fresh backup first (so the copy is current), downloads it to OUTPUT_DIR (default var/backups, git-ignored) and
keeps the newest 30 copies. Restore with ``mita-admin restore FILE TARGET``. Uses only the standard library.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request as u
from pathlib import Path

BASE = os.environ.get("MITA_BASE_URL", "https://mitaungkot.muwahid.org").rstrip("/")
UA = {"User-Agent": "mita-backup-pull/1"}


def call(method: str, path: str, body: dict | None = None, token: str | None = None) -> bytes:
    headers = dict(UA)
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = u.Request(BASE + "/api/v1" + path, method=method, headers=headers, data=json.dumps(body).encode() if body is not None else None)
    with u.urlopen(req, timeout=300) as res:
        return res.read()


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "var" / "backups"
    login = json.loads(call("POST", "/auth/login", {"email": os.environ["MITA_ROOT_EMAIL"], "password": os.environ["MITA_ROOT_PASSWORD"]}))
    token = login["access_token"]
    made = json.loads(call("POST", "/admin/backups", token=token))
    data = call("GET", f"/admin/backups/{made['name']}", token=token)
    out.mkdir(parents=True, exist_ok=True)
    (out / made["name"]).write_bytes(data)
    for old in sorted(out.glob("mitaungkot-*.sqlite.gz"))[:-30]:
        old.unlink()
    print(f"saved {out / made['name']} ({len(data) // 1024} KiB, integrity {made['integrity']})")


if __name__ == "__main__":
    main()
