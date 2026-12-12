"""Stamp a deploy with exactly what it contains, and later prove the public repository matches the running site.

    python deploy/build_info.py write     run on the laptop before deploying: refuses a dirty tree or an unpushed commit,
                                          then writes BUILD.json (git-ignored; the deploy bundle ships it)
    python deploy/build_info.py verify    compares the GitHub repository with the running site (needs network)

BUILD.json holds the commit, a hash of every git-tracked file under api/ (the code the server runs) and a hash of the
built web app (web/dist). ``verify`` recomputes the code hash from the pushed commit, rebuilds the web app from a clean
checkout of that commit and compares both with what the live site reports at /api/v1/health.
Packs under data/packs are data, refreshed on the server every few hours, so they are deliberately not part of the hash.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request as u
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://mitaungkot.muwahid.org"


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def tree_hash(files: list[tuple[str, bytes]]) -> str:
    h = hashlib.sha256()
    for name, data in sorted(files):
        h.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()


def api_hash(root: Path, names: list[str]) -> str:
    return tree_hash([(n, (root / n).read_bytes()) for n in names if n.startswith("api/")])


def dist_hash(dist: Path) -> str:
    return tree_hash([(str(p.relative_to(dist)).replace("\\", "/"), p.read_bytes()) for p in dist.rglob("*") if p.is_file()])


def write() -> None:
    dirty = git("status", "--porcelain")
    if dirty:
        sys.exit("Working tree has uncommitted changes; commit and push first so the site matches the repository:\n" + dirty)
    git("fetch", "origin", "main")
    head = git("rev-parse", "HEAD")
    if head != git("rev-parse", "origin/main"):
        sys.exit("HEAD is not the pushed origin/main commit; push first.")
    names = git("ls-files").splitlines()
    info = {"commit": head, "api_sha256": api_hash(ROOT, names), "web_dist_sha256": dist_hash(ROOT / "web" / "dist")}
    (ROOT / "BUILD.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    print("BUILD.json", info)


def verify() -> None:
    req = u.Request(f"{SITE}/api/v1/health", headers={"User-Agent": "parity-check"})
    live = json.loads(u.urlopen(req, timeout=60).read())["build"]
    print("live build:", live)
    problems: list[str] = []
    if live["commit"] != git("ls-remote", "origin", "refs/heads/main").split()[0]:
        problems.append("the live commit is not the head of GitHub main")
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "repo"
        remote = git("remote", "get-url", "origin")
        subprocess.run(["git", "clone", "-q", remote, str(clone)], check=True)
        subprocess.run(["git", "checkout", "-q", live["commit"]], cwd=clone, check=True)
        names = git("ls-files", cwd=clone).splitlines()
        if api_hash(clone, names) != live["api_sha256"]:
            problems.append("api/ code from the commit differs from what the site runs")
        npm = shutil.which("npm") or "npm"
        subprocess.run([npm, "ci", "--silent"], cwd=clone / "web", check=True)
        subprocess.run([npm, "run", "build", "--silent"], cwd=clone / "web", check=True)
        if dist_hash(clone / "web" / "dist") != live["web_dist_sha256"]:
            problems.append("the web app built from the commit differs from the one the site serves")
    print("MATCH: the repository at that commit is byte-identical to the running site (code and web app)." if not problems else "MISMATCH:\n- " + "\n- ".join(problems))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    {"write": write, "verify": verify}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
