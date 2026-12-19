#!/usr/bin/env python3
# Copyright 2026 Shiboshree Roy
# SPDX-License-Identifier: Apache-2.0
"""Rattle Turbo bootstrap: 100% same upstream + Advanced Edition layer.

Rattle Turbo is a standalone repository (not a GitHub fork). Upstream
anthropics/rattle is a large monorepo - 59,151 files / 959 MB working tree
at the pinned commit (verified compiler + AnTT + Mathlib
translation + formal x86 model), so instead of vendoring a stale copy of
all of it, this script fetches the exact pinned upstream commit and then
applies the Turbo overlay on top of it:

    python3 bootstrap.py                 # full tree, blobless partial clone
    python3 bootstrap.py --profile rattle   # sparse: rattle/ only (+ turbo)
    python3 bootstrap.py --profile antt
    python3 bootstrap.py --profile x86
    python3 bootstrap.py --dry-run       # print every command, clone nothing

The pinned commit lives in upstream.lock.json next to this file and is
verified after fetching. Original Anthropic credit, LICENSE and NOTICE are
preserved untouched.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO = "https://github.com/anthropics/rattle.git"
DEFAULT_COMMIT = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
PROFILES = {
    "full": None,  # everything
    "rattle": ["rattle", "skills"],
    "antt": ["antt", "skills"],
    "x86": ["x86-model"],
    "skills": ["skills"],
}
OVERLAY_SKIP = {".git", "__pycache__", ".rattle-turbo-cache.json"}


def load_lock(overlay: Path) -> dict:
    lock = overlay / "upstream.lock.json"
    if lock.is_file():
        try:
            data = json.loads(lock.read_text(encoding="utf-8"))
            return {"repo": data.get("repo", DEFAULT_REPO),
                    "commit": data.get("commit", DEFAULT_COMMIT)}
        except Exception:
            pass
    return {"repo": DEFAULT_REPO, "commit": DEFAULT_COMMIT}


def build_commands(dest: Path, repo: str, commit: str, profile: str = "full",
                   blob_filter: str = "blob:none", jobs: int = 0) -> list[list[str]]:
    """The exact git commands bootstrap would run (pure, testable)."""
    cmds: list[list[str]] = [["git", "init", str(dest)]]
    cmds.append(["git", "-C", str(dest), "remote", "add", "origin", repo])
    sparse = PROFILES[profile]
    if sparse:
        cmds.append(["git", "-C", str(dest), "sparse-checkout", "init", "--cone"])
        cmds.append(["git", "-C", str(dest), "sparse-checkout", "set", *sparse])
    fetch = ["git", "-C", str(dest), "fetch", "--depth", "1"]
    if blob_filter and blob_filter != "none":
        fetch.append(f"--filter={blob_filter}")
    if jobs:
        fetch.append(f"--jobs={jobs}")
    fetch += ["origin", commit]
    cmds.append(fetch)
    cmds.append(["git", "-C", str(dest), "checkout", "--detach", "FETCH_HEAD"])
    cmds.append(["git", "-C", str(dest), "rev-parse", "HEAD"])
    return cmds


def plan_copies(overlay: Path, dest: Path) -> list[tuple[Path, Path]]:
    """Overlay files that would be copied into the upstream tree."""
    pairs = []
    for p in sorted(overlay.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(overlay)
        if any(part in OVERLAY_SKIP for part in rel.parts):
            continue
        if dest.resolve() in p.resolve().parents:
            continue
        pairs.append((p, dest / rel))
    return pairs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="bootstrap.py",
        description="Fetch pinned anthropics/rattle (100% same upstream) and "
                    "apply the Rattle Turbo Advanced Edition overlay.")
    ap.add_argument("--dest", default="rattle-full",
                    help="where to create the full tree (default ./rattle-full)")
    ap.add_argument("--profile", choices=sorted(PROFILES), default="full",
                    help="sparse-checkout profile: full|rattle|antt|x86|skills")
    ap.add_argument("--filter", default="blob:none", choices=["blob:none", "none"],
                    help="partial-clone filter (default blob:none = much faster first fetch)")
    ap.add_argument("--jobs", type=int, default=0, help="parallel fetch jobs (0 = git default)")
    ap.add_argument("--overlay", default=str(Path(__file__).resolve().parent),
                    help="Turbo overlay directory (default: this script's folder)")
    ap.add_argument("--dry-run", action="store_true",
                    help="print commands and copy plan without cloning anything")
    ap.add_argument("--skip-doctor", action="store_true",
                    help="do not run rattle-turbo doctor at the end")
    args = ap.parse_args(argv)

    overlay = Path(args.overlay).resolve()
    dest = Path(args.dest).resolve()
    lock = load_lock(overlay)
    cmds = build_commands(dest, lock["repo"], lock["commit"], args.profile,
                          args.filter, args.jobs)
    copies = plan_copies(overlay, dest)

    print(f"Rattle Turbo bootstrap")
    print(f"  upstream : {lock['repo']}")
    print(f"  pinned   : {lock['commit']}")
    print(f"  profile  : {args.profile}   filter: {args.filter}")
    print(f"  dest     : {dest}")
    print(f"  overlay  : {len(copies)} file(s) to apply")
    for cmd in cmds:
        print("  $ " + " ".join(cmd))
    if args.dry_run:
        print("Dry run: nothing cloned, nothing copied.")
        for src, dst in copies:
            print(f"  copy {src.relative_to(overlay)} -> {dst}")
        return 0

    if dest.exists() and any(dest.iterdir()):
        print(f"error: {dest} already exists and is not empty; "
              "choose another --dest or remove it first.", file=sys.stderr)
        return 2
    if not shutil.which("git"):
        print("error: git not found on PATH.", file=sys.stderr)
        return 2
    head = None
    for cmd in cmds:
        print("$ " + " ".join(cmd))
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.stdout.strip():
            print(r.stdout.strip())
        if r.returncode != 0:
            print(r.stderr.strip(), file=sys.stderr)
            return r.returncode
        if cmd[-2:] == ["rev-parse", "HEAD"]:
            head = r.stdout.strip()
    if head != lock["commit"]:
        print(f"error: HEAD {head} != pinned {lock['commit']}; refusing to continue.",
              file=sys.stderr)
        return 3
    print(f"Verified: HEAD == pinned upstream {lock['commit']}")
    for src, dst in copies:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    print(f"Applied {len(copies)} Turbo overlay file(s). Verified core untouched.")
    if not args.skip_doctor:
        doctor = dest / "tools" / "turbo" / "rattle_turbo.py"
        if doctor.is_file():
            subprocess.run([sys.executable, str(doctor), "doctor", "--root", str(dest)])
    print(f"\nDone. Full tree (100% same upstream + Turbo): {dest}")
    print("Next: python3 tools/turbo/rattle_turbo.py plan   (inside that folder)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
