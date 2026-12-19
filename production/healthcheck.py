#!/usr/bin/env python3
# Copyright 2026 Shiboshree Roy
# SPDX-License-Identifier: Apache-2.0
"""Post-build healthcheck for a bootstrapped Rattle toolchain.

Checks (honestly skipping what cannot run):
  - rattle/build/rattle exists and is executable
  - --help/--version smoke, ONLY if the binary is present
  - library .rti artefacts present (bazel-bin/library/*/*.rti)
  - disk free + fingerprint cache stats

No binary -> verdict SKIPPED with the bootstrap command, never a fake PASS.
Zero dependencies, Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "3.0.0"


def healthcheck(tree: Path) -> dict:
    tree = Path(tree)
    # Accept either the upstream root (contains rattle/) or rattle/ itself.
    rattle_dir = tree / "rattle" if (tree / "rattle").is_dir() else tree
    binary = rattle_dir / "build" / "rattle"
    checks: list[dict] = []

    def add(name, status, detail):
        checks.append({"name": name, "status": status, "detail": detail})

    present = binary.is_file()
    executable = present and os.access(binary, os.X_OK)
    add("compiler-binary", "PASS" if executable else "SKIP" if not present else "FAIL",
        f"{binary} ({binary.stat().st_size} bytes)" if present
        else f"{binary} not found - bootstrap first: "
             "python3 production/bootstrap_compiler.py --tree <tree> "
             "(12+ cores / 32 GiB / 4-6 h upstream)")
    if present and not executable:
        checks[-1]["detail"] += " (exists but not executable: chmod +x it)"

    if executable:
        smoked = False
        for args in (["--help"], ["--version"], ["help"]):
            try:
                r = subprocess.run([str(binary), *args], capture_output=True,
                                   text=True, timeout=30)
                out = (r.stdout or r.stderr).strip().splitlines()
                if out:
                    add("compiler-smoke", "PASS",
                        f"{' '.join(args)} -> {out[0][:120]}")
                    smoked = True
                    break
            except Exception as exc:
                add("compiler-smoke", "FAIL", f"{' '.join(args)}: {exc}")
                smoked = True
                break
        if not smoked:
            add("compiler-smoke", "WARN", "binary ran but printed nothing")
    else:
        add("compiler-smoke", "SKIP", "no binary to smoke-test")

    rti = sorted(rattle_dir.glob("bazel-bin/library/*/*.rti"))
    add("library-rti", "PASS" if rti else "SKIP",
        f"{len(rti)} .rti files: " + ", ".join(p.name for p in rti[:8])
        if rti else "no bazel-bin/library/*/*.rti yet "
                    "(build: cd rattle && bazel build //library/...)")

    disk = shutil.disk_usage(tree if tree.exists() else Path.cwd())
    add("disk-free", "PASS" if disk.free > 10 * 1024**3 else "WARN",
        f"{disk.free / 1024**3:.1f} GiB free")

    cache = tree / ".rattle-turbo-cache.json"
    if cache.is_file():
        try:
            n = len(json.loads(cache.read_text(encoding="utf-8")).get("files", {}))
            add("fingerprint-cache", "PASS", f"{n} files cached")
        except Exception:
            add("fingerprint-cache", "WARN", "cache present but unreadable")
    else:
        add("fingerprint-cache", "SKIP", "no cache yet (run: fingerprint)")

    statuses = [c["status"] for c in checks]
    verdict = ("FAIL" if "FAIL" in statuses else
               "SKIPPED" if not present else
               "WARN" if "WARN" in statuses else "PASS")
    return {"tool": "rattle-turbo-healthcheck", "version": VERSION,
            "tree": str(tree), "binary": str(binary),
            "compiler_present": present, "checks": checks, "verdict": verdict}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tree", default="rattle-full",
                    help="upstream tree root (contains rattle/) or rattle/ itself")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    data = healthcheck(Path(args.tree))
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(f"Rattle Turbo healthcheck: {data['verdict']}  (tree={data['tree']})")
        for c in data["checks"]:
            print(f"  [{c['status']:<4}] {c['name']}: {c['detail']}")
    return 1 if data["verdict"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
