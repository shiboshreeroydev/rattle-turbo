#!/usr/bin/env python3
"""Package a built Rattle compiler into a release tarball with checksums+SBOM.

Input: path to build/rattle (from production/bootstrap_compiler.py).
Output in dist/: rattle-turbo-<version>-x86_64-linux.tar.gz containing
  bin/rattle, install.sh, README-RELEASE.md, SHA256SUMS, sbom.json
SBOM-lite records file hashes, the pinned upstream commit
(upstream.lock.json), Turbo version and build metadata. It is a manifest,
not a substitute for upstream NOTICE/LICENSE (both are included).

Honest label baked into README-RELEASE.md: upstream Rattle is a research
preview, not security audited; the rattle executable is not verified
(links AnTT+musl). Packaging does not change that.

Usage: python3 production/package_release.py --binary rattle-full/rattle/build/rattle
       python3 production/package_release.py --dry-run   # dummy binary, for tests
Zero dependencies, Python 3.10+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "2.0.0"

INSTALL_SH = """#!/bin/sh
# Rattle Turbo release installer (x86-64 Linux only, upstream constraint).
set -eu
PREFIX="${1:-$HOME/.local}"
mkdir -p "$PREFIX/bin"
cp "$(dirname "$0")/bin/rattle" "$PREFIX/bin/rattle"
chmod +x "$PREFIX/bin/rattle"
echo "Installed: $PREFIX/bin/rattle"
echo "WARNING: upstream Rattle is a research preview, not security audited;"
echo "the rattle executable is not verified (links AnTT+musl). See README-RELEASE.md"
"""

README_RELEASE = """# Rattle Turbo {version} — compiler release (x86-64 Linux)

Built by self-hosting bootstrap: Cargo builds AnTT, AnTT builds a first
compiler, the compiler (written in Rattle) rebuilds itself four times with
the last two O3 builds byte-identical. Upstream pinned commit: {commit}
(anthropics/rattle, Apache-2.0; LICENSE/NOTICE included in this tarball).

## Honest production status
- Upstream is a RESEARCH PREVIEW, not security audited, not maintained.
- The `rattle` executable is NOT verified (links AnTT + musl); backend
  proofs must be rechecked with AnTT alone for a verified claim.
- x86-64 Linux only; language/stdlib incomplete; verified programs can
  still abort on stack/heap exhaustion; known holes are listed in the
  upstream threat model. Do not use for untrusted/malicious code.
- `rattle build --unproved` skips all proofs: fastest iteration, NO
  guarantees, never for production artifacts.

Install: ./install.sh [prefix]   Verify: sha256sum -c SHA256SUMS
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def package(binary: Path, out_dir: Path, version: str = VERSION) -> dict:
    lock = json.loads((ROOT / "upstream.lock.json").read_text())
    commit = lock["commit"]
    files: dict[str, bytes] = {}
    files["bin/rattle"] = binary.read_bytes()
    files["install.sh"] = INSTALL_SH.encode()
    files["README-RELEASE.md"] = README_RELEASE.format(version=version, commit=commit).encode()
    for name in ("LICENSE", "NOTICE"):
        p = ROOT / name
        if p.is_file():
            files[name] = p.read_bytes()
    sbom = {
        "name": "rattle-turbo", "version": version, "edition": "Advanced Edition Production Pack",
        "upstream": {"repo": lock["repo"], "commit": commit, "license": lock["license"]},
        "built_on": {"platform": platform.platform(), "machine": platform.machine()},
        "packaged_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "compiler_verified": False,
        "compiler_verified_note": "rattle executable links AnTT+musl and is not verified (upstream); "
                                  "recheck backend proofs with AnTT alone",
        "files": [{"path": k, "bytes": len(v), "sha256": sha256(v)}
                  for k, v in sorted(files.items())],
    }
    files["sbom.json"] = (json.dumps(sbom, indent=2) + "\n").encode()
    sums = "".join(f"{sha256(v)}  {k}\n" for k, v in sorted(files.items()))
    files["SHA256SUMS"] = sums.encode()
    out_dir.mkdir(parents=True, exist_ok=True)
    tar_path = out_dir / f"rattle-turbo-{version}-x86_64-linux.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tar:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = int(time.time())
            info.mode = 0o755 if name in ("bin/rattle", "install.sh") else 0o644
            import io
            tar.addfile(info, io.BytesIO(data))
    return {"tarball": str(tar_path), "bytes": tar_path.stat().st_size,
            "sha256": sha256(tar_path.read_bytes()), "sbom": sbom,
            "files": sorted(files)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--binary", help="path to built build/rattle")
    p.add_argument("--out", default="dist")
    p.add_argument("--version", default=VERSION)
    p.add_argument("--dry-run", action="store_true",
                   help="package a dummy binary (tests/pipeline check; NOT a real compiler)")
    a = p.parse_args(argv)
    if a.dry_run:
        with tempfile.TemporaryDirectory() as td:
            dummy = Path(td) / "rattle"
            dummy.write_bytes(b"#!/bin/sh\necho dummy-rattle-for-packaging-test\n")
            result = package(dummy, Path(a.out), a.version)
        print("DRY RUN: dummy binary packaged; this is NOT a real compiler release.")
    elif a.binary:
        b = Path(a.binary)
        if not b.is_file():
            print(f"error: binary not found: {b} (bootstrap first: "
                  "production/bootstrap_compiler.py)", )
            return 2
        result = package(b, Path(a.out), a.version)
    else:
        p.error("give --binary PATH or --dry-run")
    print(json.dumps({k: result[k] for k in ("tarball", "bytes", "sha256", "files")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
