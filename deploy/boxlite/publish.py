"""Deploy Mita Ungkot to a BoxLite Cloud box: always reachable by URL, stops when idle, wakes on access.

The SDK has no Windows wheel, so run it in a Linux container from the repository root:

    docker run --rm -v "$PWD:/work" -w /work --env-file .env python:3.12-slim \\
        sh -c "pip install -q boxlite && python deploy/boxlite/publish.py"

Needs BOXLITE_API_KEY (and optionally BOXLITE_REST_URL) in the environment. Re-running updates the code in
place on the existing box. The box keeps its disk while stopped, so the installed virtualenv, the database
and the refreshed data packs survive an idle stop; only the disk is billed while it sleeps.
"""

from __future__ import annotations

import asyncio
import os
import shlex
import tarfile
import tempfile
from pathlib import Path

import boxlite

ROOT = Path(__file__).resolve().parents[2]
NAME = "mita-ungkot"
PORT = 8000
SKIP = {".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules", ".mypy_cache"}

START = """#!/bin/sh
set -e
cd /app
mkdir -p state/packages
[ -f state/secret ] || python -c 'import secrets; print(secrets.token_urlsafe(48))' > state/secret
DEPS="$(md5sum api/pyproject.toml | cut -d' ' -f1)"
if [ ! -x venv/bin/mita-api ] || [ "$(cat state/deps 2>/dev/null)" != "$DEPS" ]; then
  [ -d venv ] || python -m venv venv
  venv/bin/pip install -q --no-cache-dir -e api
  echo "$DEPS" > state/deps
fi
export MITA_HOST=0.0.0.0 MITA_PORT=8000 MITA_SECRET_KEY="$(cat state/secret)" \\
  MITA_DATABASE_URL=sqlite:////app/state/mitaungkot.sqlite MITA_PACKAGES_DIR=/app/state/packages \\
  MITA_PACKS_DIR=/app/state/packs MITA_EPHEMERIS_DIR=/app/state/ephemeris MITA_REFRESH_INTERVAL_SEC=21600 MITA_PUBLIC_BASE_URL=https://mitaungkot.muwahid.org MITA_BACKUP_INTERVAL_SEC=86400 MITA_BASELINE_REFRESH_INTERVAL_SEC=604800
[ -f state/outside.env ] && { set -a; . state/outside.env; set +a; }
# the BoxLite proxy answers CORS itself (preflight and headers); a second header from the app makes browsers refuse it
export MITA_WELLKNOWN_DISCOVERY=true MITA_SANDBOX_VERIFY=true MITA_CORS_ORIGINS='[]'
exec venv/bin/mita-api
"""


def make_bundle(target: Path) -> None:
    def keep(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        return None if SKIP & set(Path(info.name).parts) or info.name.endswith(".sqlite") else info

    with tarfile.open(target, "w:gz") as tar:
        tar.add(ROOT / "api", arcname="api", filter=keep)
        tar.add(ROOT / "data" / "packs", arcname="data/packs", filter=keep)
        tar.add(ROOT / "web" / "dist", arcname="web/dist", filter=keep)
        if (ROOT / "BUILD.json").is_file():  # stamped by deploy/build_info.py: the commit and hashes this site was built from
            tar.add(ROOT / "BUILD.json", arcname="BUILD.json")


async def run(box: boxlite.Box, *argv: str) -> tuple[int, str]:
    execution = await box.exec(argv[0], args=list(argv[1:]))
    out = "".join([c async for c in execution.stdout()])
    result = await execution.wait()
    return result.exit_code, out


async def main() -> None:
    runtime = boxlite.Boxlite.rest(
        boxlite.BoxliteRestOptions(
            url=os.environ.get("BOXLITE_REST_URL", "https://api.boxlite.ai"),
            credential=boxlite.ApiKeyCredential(os.environ["BOXLITE_API_KEY"]),
        )
    )
    try:
        box = await runtime.get(NAME)
        existing = box is not None
        if box is None:
            box = await runtime.create(
                boxlite.BoxOptions(
                    image="python:3.12-slim",
                    cpus=1,
                    memory_mib=2048,
                    disk_size_gb=8,
                    auto_stop=900,  # sleep after 15 idle minutes: only the disk is billed
                    auto_delete=0,
                    auto_resume=True,  # the next request to the URL wakes it
                    detach=True,
                    entrypoint=["sh", "-c", "while [ ! -f /app/start.sh ]; do sleep 2; done; exec sh /app/start.sh"],
                    network=boxlite.NetworkSpec(inbound=boxlite.InboundNetworkSpec(mode="enabled")),
                ),
                name=NAME,
            )
        print("box", box.id, flush=True)
        await box.start()
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle.tgz"
            make_bundle(bundle)
            print("bundle", bundle.stat().st_size // 1024, "KiB", flush=True)
            await run(box, "mkdir", "-p", "/app")
            await box.copy_in(str(bundle), "/workspace/bundle.tgz")
            start = Path(tmp) / "start.sh"
            start.write_text(START, newline="\n")
            await box.copy_in(str(start), "/workspace/start.sh")
            outside = Path(tmp) / "outside.env"  # keys for outside services and the wording model, from the local environment; never in the bundle
            names = ("WELLKNOWN_API_KEY", "SANDCOVERY_API_KEY", "MITA_LLM_BASE_URL", "MITA_LLM_API_KEY", "MITA_LLM_MODEL")
            lines = [f"{n}={shlex.quote(os.environ[n])}" for n in names if os.environ.get(n)]
            outside.write_text("\n".join(lines) + "\n", newline="\n")
            await box.copy_in(str(outside), "/workspace/outside.env")
        code, out = await run(box, "sh", "-c", "cd /app && tar xzf /workspace/bundle.tgz && mv /workspace/start.sh /app/start.sh && mkdir -p /app/state && mv /workspace/outside.env /app/state/outside.env && chmod 600 /app/state/outside.env && echo unpacked")
        print(out.strip(), code, flush=True)
        if existing:  # a running process still holds the old code: restart the box to load the new one
            await box.stop()
            for _ in range(12):  # the stop is asynchronous: start once it has settled
                await asyncio.sleep(5)
                try:
                    await box.start()
                    break
                except boxlite.errors.InvalidArgumentError:
                    continue
        for attempt in range(90):  # first boot installs the dependencies: a few minutes
            code, out = await run(
                box, "python", "-c",
                f"import urllib.request as u; print(u.urlopen('http://127.0.0.1:{PORT}/api/v1/health', timeout=3).status)",
            )
            if code == 0 and "200" in out:
                break
            await asyncio.sleep(10)
        else:
            raise SystemExit("app did not become healthy in 15 minutes")
        print("healthy", flush=True)
        tunnel = await box.network.tunnel(("127.0.0.1", PORT))
        print("URL", tunnel.uri(), flush=True)
    finally:
        runtime.close()


asyncio.run(main())
