"""Publish Mita Ungkot as a Docker Space on Hugging Face: an always-on host that does not need a laptop.

    HF_TOKEN=hf_... python deploy/hf/push.py --repo <user>/mita-ungkot [--private]

The Space builds the repository's own Dockerfile, so the container is the same one that runs on the
laptop. The token needs write access. It is read from the environment and is never stored.
State (accounts, saved missions) lives on the Space's disk and resets on a rebuild; the satellite
packs are re-seeded from the image and re-fetched by the connector every six hours.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
CARD = """---
title: Mita Ungkot
emoji: 🎣
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8000
pinned: false
short_description: Verified, offline-capable fishing-trip advisor (MCP)
---

"""
IGNORE = [
    ".env", ".env.*", "var/**", ".git/**", "**/.venv/**", "**/node_modules/**", "web/dist/**",
    "**/__pycache__/**", "**/.pytest_cache/**", "**/.ruff_cache/**", "**/*.tsbuildinfo",
    "data/*.sqlite*", "data/packages/**", "compose.laptop.yml", "deploy/hf/push.py",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, help="<user>/<space-name>")
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()
    from huggingface_hub import get_token

    token = os.environ.get("HF_TOKEN") or get_token()  # env first, then `hf auth login`
    if not token:
        print("set HF_TOKEN or run `hf auth login` (a write token)", file=sys.stderr)
        return 2
    api = HfApi(token=token)
    api.create_repo(args.repo, repo_type="space", space_sdk="docker", private=args.private, exist_ok=True)
    api.upload_folder(
        repo_id=args.repo,
        repo_type="space",
        folder_path=str(ROOT),
        ignore_patterns=IGNORE + ["README.md"],
        commit_message="Deploy Mita Ungkot",
    )
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    api.upload_file(
        path_or_fileobj=(CARD + readme).encode("utf-8"),
        path_in_repo="README.md",
        repo_id=args.repo,
        repo_type="space",
        commit_message="Space card",
    )
    api.add_space_secret(args.repo, "MITA_SECRET_KEY", os.environ.get("MITA_SECRET_KEY") or os.urandom(32).hex())
    owner, name = args.repo.split("/")
    print(f"https://huggingface.co/spaces/{args.repo}  ->  https://{owner}-{name}.hf.space")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
