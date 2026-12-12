"""Create the three demonstration accounts (root, superadmin ID, fisher) on the running BoxLite box.

Run from the repository root in a Linux container, like publish.py:

    docker run --rm -v "$PWD:/work" -w /work --env-file .env python:3.12-slim \\
        sh -c "pip install -q boxlite && python deploy/boxlite/seed_demo.py"

Random passwords are generated on the box and written to data/demo-accounts-boxlite.txt (git-ignored);
they are never printed.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import boxlite

ROOT = Path(__file__).resolve().parents[2]
NAME = "mita-ungkot"
ENV = (
    "MITA_DATABASE_URL=sqlite:////app/state/mitaungkot.sqlite MITA_PACKAGES_DIR=/app/state/packages "
    "MITA_PACKS_DIR=/app/state/packs MITA_EPHEMERIS_DIR=/app/state/ephemeris"
)


async def run(box: boxlite.Box, *argv: str) -> tuple[int, str]:
    execution = await box.exec(argv[0], args=list(argv[1:]))
    out = "".join([c async for c in execution.stdout()])
    return (await execution.wait()).exit_code, out


async def main() -> None:
    runtime = boxlite.Boxlite.rest(
        boxlite.BoxliteRestOptions(
            url=os.environ.get("BOXLITE_REST_URL", "https://api.boxlite.ai"),
            credential=boxlite.ApiKeyCredential(os.environ["BOXLITE_API_KEY"]),
        )
    )
    try:
        box = await runtime.get(NAME)
        if box is None:
            raise SystemExit("box not found; run publish.py first")
        await box.start()
        code, out = await run(box, "sh", "-c", f"cd /app && {ENV} venv/bin/mita-admin seed-demo /app/state/demo-accounts.txt")
        print(out.strip(), code)
        _, text = await run(box, "cat", "/app/state/demo-accounts.txt")
        target = ROOT / "data" / "demo-accounts-boxlite.txt"
        target.write_text(text, encoding="utf-8")
        print("written", target.name, len(text), "chars")
    finally:
        runtime.close()


asyncio.run(main())
