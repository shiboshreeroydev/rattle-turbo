#!/usr/bin/env python3
# Copyright 2026 Shiboshree Roy
# SPDX-License-Identifier: Apache-2.0
"""Rattle Turbo - Advanced Edition developer/performance layer.

A zero-dependency (Python 3.10+ standard library only) companion CLI for the
Rattle repository (Anthropic's verified Rust-like language + AnTT proof
assistant + formal x86 model, Apache-2.0).

IMPORTANT, BY DESIGN: this tool never modifies the verified compiler, the
AnTT proof assistant, or the x86 model. Touching verified core would break
proofs. Rattle Turbo makes the *workflow around* that core faster and more
advanced instead:

  doctor         Is this machine ready? OS/CPU/RAM/disk + toolchain checks
                 with actionable fix hints, before you burn hours on a build.
  plan           Git-diff incremental planner: changed files -> the minimal
                 build/test commands for exactly those areas. A docs-only
                 change needs no compiler build at all.
  fingerprint    Parallel blake2b content hashing of the whole tree with a
                 persistent cache; warm runs skip unchanged files.
  check          Run many shell checks in parallel with per-check timing.
  bench          Time any command N times (min/median/mean/p95/max).
  bench-compare  Compare two bench reports; regression verdict in %.
  audit          Repo health: areas, largest files, TODO/FIXME/HACK counts,
                 possible-secret scan (file+line only, never the value).
  version        Print version.

Works on Windows and Linux. The Rattle compiler itself targets x86-64 Linux
only (use WSL2 on Windows for the compiler); Rattle Turbo runs natively
everywhere.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

VERSION = "2.0.0"
CACHE_NAME = ".rattle-turbo-cache.json"
SKIP_DIRS = {
    ".git", "__pycache__", ".mypy_cache", ".pytest_cache", "node_modules",
    "bazel-out", "bazel-bin", "bazel-testlogs", ".lake", "target",
}
SKIP_PREFIXES = ("bazel-",)
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz",
    ".xz", ".bz2", ".7z", ".exe", ".dll", ".so", ".dylib", ".o", ".a",
    ".rlib", ".rti", ".wasm", ".mp4", ".mp3", ".wav", ".ttf", ".woff",
    ".woff2", ".bin", ".dat", ".pyc",
}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def find_root(start: Path | None = None) -> Path:
    """Walk up from start (default cwd) looking for the repo root."""
    cur = (start or Path.cwd()).resolve()
    for cand in [cur, *cur.parents]:
        if (cand / "rattle").is_dir() and (cand / "antt").is_dir():
            return cand
        if (cand / "tools" / "turbo" / "rattle_turbo.py").is_file():
            return cand
    return cur


def human_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024.0
    return f"{n:.1f} TB"


def iter_files(root: Path):
    """Yield repo-relative posix paths of files under root, skipping junk."""
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and not d.startswith(SKIP_PREFIXES)
        )
        for name in sorted(filenames):
            if name == CACHE_NAME:
                continue
            p = Path(dirpath) / name
            if p.is_symlink():
                continue
            yield p.relative_to(root).as_posix(), p


def run_version(cmd: str) -> str | None:
    exe = shutil.which(cmd)
    if not exe:
        return None
    for args in ([exe, "--version"], [exe, "version"], [exe, "-version"]):
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=10)
            out = (r.stdout or r.stderr).strip().splitlines()
            if out:
                return out[0].strip()[:120]
        except Exception:
            continue
    return "present (version unknown)"


def total_ram_bytes() -> int | None:
    try:
        if hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
            return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except Exception:
        pass
    try:  # Windows
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):  # type: ignore[attr-defined]
            return int(stat.ullTotalPhys)
    except Exception:
        pass
    return None


def emit(data: dict, as_json: bool, text: str) -> None:
    print(json.dumps(data, indent=2) if as_json else text)


# --------------------------------------------------------------------------
# doctor
# --------------------------------------------------------------------------

TOOLS = [
    ("python3", "Python 3.10+ runs Rattle Turbo itself"),
    ("git", "needed to clone/update the repository"),
    ("bazel", "install Bazelisk as `bazel` (https://bazel.build/install/bazelisk); Rattle's build is Bazel-driven"),
    ("bazelisk", "alternative name for the Bazel launcher"),
    ("rustc", "install via rustup (https://rustup.rs); AnTT is built with Cargo/rustc"),
    ("cargo", "install via rustup (https://rustup.rs); builds AnTT"),
    ("rustup", "needed for `rustup target add x86_64-unknown-linux-musl` before bootstrapping"),
    ("clang", "a C compiler is needed by parts of the toolchain"),
    ("gcc", "gcc is required by the Rattle build (see rattle/README.md)"),
    ("lake", "Lean's build tool, needed only for the x86-model (Lean) parts"),
]


def doctor(root: Path) -> dict:
    tools = {}
    for name, hint in TOOLS:
        ver = run_version(name)
        if name == "python3" and ver is None:
            ver = f"Python {platform.python_version()} (this interpreter)"
        tools[name] = {"present": ver is not None, "version": ver, "hint": hint}
    ram = total_ram_bytes()
    disk = shutil.disk_usage(root if root.exists() else Path.cwd())
    compiler = root / "rattle" / "build" / "rattle"
    compiler_exe = compiler.with_suffix(".exe")
    hints: list[str] = []
    if platform.system() == "Windows":
        hints.append("Windows detected: Rattle Turbo runs natively, but the Rattle compiler "
                     "targets x86-64 Linux only - build/run it inside WSL2 (Ubuntu).")
    if not (tools["bazel"]["present"] or tools["bazelisk"]["present"]):
        hints.append("No bazel/bazelisk found: install Bazelisk and put it on PATH as `bazel`.")
    if not tools["cargo"]["present"]:
        hints.append("No cargo found: install rustup, then `rustup target add x86_64-unknown-linux-musl` in antt/.")
    if ram is not None and ram < 16 * 1024**3:
        hints.append(f"RAM is {human_bytes(ram)}: upstream recommends 16 GiB to use Rattle and "
                     "32 GiB to bootstrap the compiler from source.")
    elif ram is not None and ram < 32 * 1024**3:
        hints.append(f"RAM is {human_bytes(ram)}: enough to use a built compiler (16 GiB), "
                     "below the 32 GiB recommended for bootstrapping from source.")
    if disk.free < 10 * 1024**3:
        hints.append(f"Only {human_bytes(disk.free)} disk free: upstream wants ~10 GB to use Rattle, "
                     "~100 GB to run the full test suite.")
    if not (compiler.is_file() or compiler_exe.is_file()):
        hints.append("rattle/build/rattle not found: the compiler is not built yet. Bootstrapping "
                     "takes 4-6 hours on 12 cores (see rattle/README.md#building-from-source) - "
                     "check for it before starting, and do not start it by accident.")
    if sys.version_info < (3, 10):
        hints.append("Python < 3.10: Rattle Turbo needs Python 3.10+.")
    return {
        "tool": "rattle-turbo", "version": VERSION,
        "os": platform.system(), "os_release": platform.release(),
        "machine": platform.machine(), "cpu_count": os.cpu_count(),
        "ram_bytes": ram, "ram_human": human_bytes(ram) if ram else None,
        "disk_free_bytes": disk.free, "disk_free_human": human_bytes(disk.free),
        "python": platform.python_version(),
        "root": str(root),
        "rattle_compiler_built": bool(compiler.is_file() or compiler_exe.is_file()),
        "tools": tools, "hints": hints,
    }


def cmd_doctor(args) -> int:
    data = doctor(find_root(Path(args.root) if args.root else None))
    lines = [
        f"Rattle Turbo {VERSION} - doctor",
        f"OS: {data['os']} {data['os_release']} ({data['machine']})   CPUs: {data['cpu_count']}",
        f"RAM: {data['ram_human']}   Disk free: {data['disk_free_human']}   Python: {data['python']}",
        f"Repo root: {data['root']}",
        f"Rattle compiler built (rattle/build/rattle): {'YES' if data['rattle_compiler_built'] else 'no'}",
        "", "Toolchain:",
    ]
    for name, t in data["tools"].items():
        mark = "ok " if t["present"] else "MISS"
        lines.append(f"  [{mark}] {name:<10} {t['version'] or '-'}")
    if data["hints"]:
        lines += ["", "Hints:"]
        lines += [f"  - {h}" for h in data["hints"]]
    emit(data, args.json, "\n".join(lines))
    return 0


# --------------------------------------------------------------------------
# plan (incremental planner)
# --------------------------------------------------------------------------

def area_of(path: str) -> str:
    p = path.replace("\\", "/").lstrip("./")
    if p.startswith(("tools/turbo/", ".github/workflows/turbo")) or p in (
            "run-turbo-windows.bat", "Makefile.turbo", "turbo.mk",
            "docs/ADVANCED.md", "assets/rattle-turbo-logo.svg"):
        return "turbo"
    if p.startswith("rattle/"):
        sub = p.split("/")[1] if "/" in p[7:] else ""
        if sub == "docs" or p.endswith(".md"):
            return "docs"
        return "rattle"
    if p.startswith("antt/"):
        return "docs" if p.endswith(".md") else "antt"
    if p.startswith("x86-model/"):
        return "docs" if p.endswith(".md") else "x86-model"
    if p.startswith("skills/"):
        return "skills"
    if p.endswith((".md", ".txt")) or p.startswith("docs/") or p in ("LICENSE", "NOTICE"):
        return "docs"
    return "other"


def bazel_target_for(path: str) -> str | None:
    """Infer a narrow Bazel target from a rattle/ path, when possible."""
    p = path.replace("\\", "/")
    if not p.startswith("rattle/"):
        return None
    parts = p[len("rattle/"):].split("/")
    if len(parts) < 2:
        return None
    top = parts[0]
    if top in ("library", "examples", "tests") and len(parts) >= 2:
        return f"//{top}/{parts[1]}/..."
    if top == "compiler":
        return "//compiler:proved //compiler:verdicts"
    if top == "logic":
        return "//logic/..."
    return f"//{top}/..."


def build_plan(files: list[str]) -> dict:
    files = sorted({f.replace("\\", "/").lstrip("./") for f in files if f.strip()})
    by_area: dict[str, list[str]] = {}
    for f in files:
        by_area.setdefault(area_of(f), []).append(f)
    steps: list[dict] = []

    def step(area, commands, note, est):
        steps.append({"area": area, "files": by_area.get(area, []),
                      "commands": commands, "note": note, "estimate": est})

    if "docs" in by_area and len(by_area) == 1:
        step("docs", [], "Docs-only change: NO compiler build, NO proof checking needed. "
                         "This is the planner's biggest speed win - upstream has no such shortcut.",
             "seconds")
    elif "docs" in by_area:
        step("docs", [], "Documentation files changed alongside code: no build step for the docs themselves.", "seconds")
    if "turbo" in by_area:
        step("turbo",
             ["python3 -m unittest discover -s tools/turbo -v",
              "python3 tools/turbo/rattle_turbo.py doctor"],
             "Rattle Turbo layer only: pure Python, zero dependencies, verified core untouched.",
             "seconds")
    if "skills" in by_area:
        step("skills", [],
             "Agent skills changed: re-read the matching SKILL.md before writing Rattle/AnTT code "
             "(see AGENTS.md). No compiler build needed for skill text alone.", "seconds")
    if "antt" in by_area:
        step("antt", ["(cd antt && cargo test)"],
             "AnTT (Rust) changed. Note: AnTT bootstraps the Rattle compiler, so a full "
             "re-bootstrap may be needed before compiler results reflect this change.",
             "minutes (cargo), hours if re-bootstrapping")
    if "x86-model" in by_area:
        step("x86-model", ["(cd x86-model && lake build)"],
             "Formal x86 model (Lean/AnTT) changed; see x86-model/README.md#building. "
             "Full model/demo builds are heavy - build the narrow target you touched first.",
             "minutes to hours")
    if "rattle" in by_area:
        targets = sorted({t for t in (bazel_target_for(f) for f in by_area["rattle"]) if t})
        cmds = [f"(cd rattle && bazel test {t})" for t in targets] or \
               ["(cd rattle && bazel test //...)  # narrow this to the crate you touched"]
        cmds.append("# Fast iteration without proofs (no guarantees): rattle build --unproved")
        step("rattle", cmds,
             "Rattle compiler/library/logic changed. Requires rattle/build/rattle to exist "
             "(bootstrap: 4-6 h on 12 cores; rebuild from existing compiler: ~45 min via "
             "./bootstrap.sh build/rattle). Full test suite is ~90+45 min on 12 cores - "
             "the narrow targets above are the fast path.",
             "minutes (narrow target) to hours (full suite)")
    if "other" in by_area:
        step("other", [], "Unclassified files: inspect manually; no automatic build step inferred.", "unknown")
    needs_compiler = any(a in by_area for a in ("rattle", "antt", "x86-model"))
    return {
        "changed_files": files, "areas": {k: len(v) for k, v in sorted(by_area.items())},
        "needs_compiler_build": needs_compiler,
        "verdict": ("No compiler build needed - fast path." if files and not needs_compiler
                    else "Compiler/proof work needed - see narrow targets below." if files
                    else "No changed files detected."),
        "steps": steps,
    }


def git_changed_files(root: Path, base: str) -> list[str]:
    files: set[str] = set()
    cmds = [
        ["git", "-C", str(root), "diff", "--name-only", base],
        ["git", "-C", str(root), "diff", "--name-only", "--cached"],
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard"],
    ]
    for cmd in cmds:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if r.returncode == 0:
                files.update(l.strip() for l in r.stdout.splitlines() if l.strip())
        except Exception:
            pass
    return sorted(files)


def cmd_plan(args) -> int:
    root = find_root(Path(args.root) if args.root else None)
    if args.files:
        files = [f for chunk in args.files for f in chunk.split(",")]
    else:
        files = git_changed_files(root, args.base)
    plan = build_plan(files)
    plan["base"] = None if args.files else args.base
    lines = [f"Rattle Turbo plan ({len(plan['changed_files'])} changed file(s))",
             f"Areas: {plan['areas'] or '{}'}", f"Verdict: {plan['verdict']}", ""]
    for s in plan["steps"]:
        lines.append(f"[{s['area']}] {len(s['files'])} file(s), estimate: {s['estimate']}")
        lines.append(f"  {s['note']}")
        for c in s["commands"]:
            lines.append(f"  $ {c}")
        lines.append("")
    emit(plan, args.json, "\n".join(lines).rstrip())
    return 0


# --------------------------------------------------------------------------
# fingerprint (parallel hashing + cache)
# --------------------------------------------------------------------------

def hash_file(p: Path) -> str:
    h = hashlib.blake2b(digest_size=16)
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(root: Path, jobs: int = 0, use_cache: bool = True) -> dict:
    root = Path(root)
    cache_path = root / CACHE_NAME
    cache: dict = {}
    if use_cache and cache_path.is_file():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8")).get("files", {})
        except Exception:
            cache = {}
    entries = list(iter_files(root))
    jobs = jobs or (os.cpu_count() or 4)
    t0 = time.perf_counter()
    results: dict[str, dict] = {}
    to_hash: list[tuple[str, Path, int, int]] = []
    hits = 0
    total_bytes = 0
    for rel, p in entries:
        try:
            st = p.stat()
        except OSError:
            continue
        total_bytes += st.st_size
        old = cache.get(rel)
        if use_cache and old and old.get("size") == st.st_size and old.get("mtime_ns") == st.st_mtime_ns:
            results[rel] = old
            hits += 1
        else:
            to_hash.append((rel, p, st.st_size, st.st_mtime_ns))

    def work(item):
        rel, p, size, mtime_ns = item
        return rel, {"size": size, "mtime_ns": mtime_ns, "blake2b": hash_file(p)}

    if jobs <= 1:
        for item in to_hash:
            rel, rec = work(item)
            results[rel] = rec
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for fut in as_completed([pool.submit(work, i) for i in to_hash]):
                rel, rec = fut.result()
                results[rel] = rec
    elapsed = time.perf_counter() - t0
    if use_cache:
        try:
            cache_path.write_text(json.dumps(
                {"tool": "rattle-turbo", "version": VERSION, "files": results},
                sort_keys=True), encoding="utf-8")
        except OSError:
            pass
    digest = hashlib.blake2b(digest_size=16)
    for rel in sorted(results):
        digest.update(rel.encode())
        digest.update(bytes.fromhex(results[rel]["blake2b"]))
    return {
        "root": str(root), "files": len(results), "bytes": total_bytes,
        "mb": round(total_bytes / 1e6, 3), "jobs": jobs,
        "cache_hits": hits, "hashed": len(to_hash),
        "seconds": round(elapsed, 4),
        "files_per_second": round(len(results) / elapsed) if elapsed > 0 else None,
        "tree_digest": digest.hexdigest(),
    }


def cmd_fingerprint(args) -> int:
    root = find_root(Path(args.root) if args.root else None)
    data = fingerprint(root, jobs=args.jobs, use_cache=not args.no_cache)
    text = (f"Fingerprint: {data['files']} files, {human_bytes(data['bytes'])} "
            f"in {data['seconds']}s (jobs={data['jobs']}, cache hits={data['cache_hits']}, "
            f"hashed={data['hashed']}, {data['files_per_second']} files/s)\n"
            f"Tree digest (blake2b): {data['tree_digest']}")
    emit(data, args.json, text)
    return 0


# --------------------------------------------------------------------------
# check (parallel shell checks)
# --------------------------------------------------------------------------

def default_checks(root: Path) -> list[tuple[str, str]]:
    py = f'"{sys.executable}"'
    turbo = root / "tools" / "turbo" / "rattle_turbo.py"
    target = turbo if turbo.is_file() else Path(__file__)
    cache = root / CACHE_NAME
    cache_cmd = (f'{py} -c "import json,sys; json.load(open(sys.argv[1]))" "{cache}"'
                 if cache.is_file() else f'{py} -c "print(\'no fingerprint cache yet - ok\')"')
    return [
        ("python-version", f'{py} -c "import sys; assert sys.version_info >= (3, 10), sys.version; print(sys.version.split()[0])"'),
        ("turbo-compiles", f'{py} -m py_compile "{target}"'),
        ("fingerprint-cache-json", cache_cmd),
    ]


def run_checks(checks: list[tuple[str, str]], jobs: int = 0, fail_fast: bool = False,
               cwd: Path | None = None) -> dict:
    jobs = jobs or (os.cpu_count() or 4)
    t0 = time.perf_counter()
    results: list[dict] = []

    def work(item):
        name, cmd = item
        start = time.perf_counter()
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                               timeout=3600, cwd=str(cwd) if cwd else None)
            return {"name": name, "command": cmd, "exit_code": r.returncode,
                    "seconds": round(time.perf_counter() - start, 4),
                    "output_tail": (r.stdout + r.stderr).strip().splitlines()[-3:]}
        except Exception as exc:  # timeout etc.
            return {"name": name, "command": cmd, "exit_code": -1,
                    "seconds": round(time.perf_counter() - start, 4),
                    "output_tail": [str(exc)]}

    if fail_fast or jobs <= 1:
        for item in checks:
            res = work(item)
            results.append(res)
            if fail_fast and res["exit_code"] != 0:
                break
    else:
        with ThreadPoolExecutor(max_workers=min(jobs, len(checks) or 1)) as pool:
            futs = {pool.submit(work, c): c[0] for c in checks}
            for fut in as_completed(futs):
                results.append(fut.result())
        order = {name: i for i, (name, _) in enumerate(checks)}
        results.sort(key=lambda r: order.get(r["name"], 99))
    failed = [r for r in results if r["exit_code"] != 0]
    return {"checks": results, "passed": len(results) - len(failed),
            "failed": len(failed), "jobs": jobs,
            "seconds": round(time.perf_counter() - t0, 4),
            "ok": not failed}


def cmd_check(args) -> int:
    root = find_root(Path(args.root) if args.root else None)
    checks = [] if args.no_defaults else default_checks(root)
    for i, raw in enumerate(args.cmd or []):
        if "=" in raw and not raw.split("=", 1)[0].strip().endswith((" ",)):
            name, cmd = raw.split("=", 1)
            checks.append((name.strip() or f"custom-{i+1}", cmd.strip()))
        else:
            checks.append((f"custom-{i+1}", raw))
    data = run_checks(checks, jobs=args.jobs, fail_fast=args.fail_fast, cwd=root)
    lines = [f"Rattle Turbo check: {data['passed']} passed, {data['failed']} failed "
             f"in {data['seconds']}s (jobs={data['jobs']})"]
    for r in data["checks"]:
        lines.append(f"  [{'PASS' if r['exit_code'] == 0 else 'FAIL'}] {r['name']} "
                     f"({r['seconds']}s, exit {r['exit_code']})")
        if r["exit_code"] != 0:
            lines += [f"      {l}" for l in r["output_tail"]]
    emit(data, args.json, "\n".join(lines))
    return 0 if data["ok"] else 1


# --------------------------------------------------------------------------
# bench / bench-compare
# --------------------------------------------------------------------------

def bench_stats(times: list[float]) -> dict:
    s = sorted(times)
    def pct(q: float) -> float:
        if len(s) == 1:
            return s[0]
        pos = q * (len(s) - 1)
        lo, hi = math.floor(pos), math.ceil(pos)
        return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (pos - lo)
    return {"runs": len(s), "min": round(s[0], 6), "median": round(statistics.median(s), 6),
            "mean": round(statistics.fmean(s), 6), "p95": round(pct(0.95), 6),
            "max": round(s[-1], 6), "times": [round(t, 6) for t in times]}


def bench(command: str, runs: int = 5, warmup: int = 1, cwd: Path | None = None) -> dict:
    def once() -> float:
        t0 = time.perf_counter()
        r = subprocess.run(command, shell=True, capture_output=True, text=True,
                           cwd=str(cwd) if cwd else None)
        dt = time.perf_counter() - t0
        if r.returncode != 0:
            raise RuntimeError(f"command failed (exit {r.returncode}): "
                               f"{(r.stdout + r.stderr).strip()[-500:]}")
        return dt
    for _ in range(max(0, warmup)):
        once()
    times = [once() for _ in range(max(1, runs))]
    return {"tool": "rattle-turbo", "version": VERSION, "command": command,
            "warmup": warmup, **bench_stats(times)}


def compare_bench(old: dict, new: dict, threshold_pct: float = 5.0) -> dict:
    old_med, new_med = float(old["median"]), float(new["median"])
    change = ((new_med - old_med) / old_med * 100.0) if old_med else 0.0
    if change > threshold_pct:
        verdict = "REGRESSION"
    elif change < -threshold_pct:
        verdict = "IMPROVEMENT"
    else:
        verdict = "NO SIGNIFICANT CHANGE"
    return {"old_median_s": old_med, "new_median_s": new_med,
            "change_pct": round(change, 2), "threshold_pct": threshold_pct,
            "speedup_x": round(old_med / new_med, 3) if new_med else None,
            "verdict": verdict,
            "old_command": old.get("command"), "new_command": new.get("command")}


def cmd_bench(args) -> int:
    command = " ".join(args.command).strip()
    if not command:
        print("bench: give a command after --, e.g. bench --runs 5 -- python3 -c \"pass\"",
              file=sys.stderr)
        return 2
    try:
        data = bench(command, runs=args.runs, warmup=args.warmup,
                     cwd=find_root(Path(args.root) if args.root else None))
    except RuntimeError as exc:
        print(f"bench failed: {exc}", file=sys.stderr)
        return 1
    if args.out:
        Path(args.out).write_text(json.dumps(data, indent=2), encoding="utf-8")
    text = (f"Bench: {command}\n  runs={data['runs']} warmup={data['warmup']}  "
            f"min={data['min']}s median={data['median']}s mean={data['mean']}s "
            f"p95={data['p95']}s max={data['max']}s"
            + (f"\n  saved: {args.out}" if args.out else ""))
    emit(data, args.json, text)
    return 0


def cmd_bench_compare(args) -> int:
    old = json.loads(Path(args.old).read_text(encoding="utf-8"))
    new = json.loads(Path(args.new).read_text(encoding="utf-8"))
    data = compare_bench(old, new, threshold_pct=args.threshold)
    text = (f"Bench compare (median): {data['old_median_s']}s -> {data['new_median_s']}s "
            f"({data['change_pct']:+.2f}%, speedup {data['speedup_x']}x, "
            f"threshold ±{data['threshold_pct']}%)\nVerdict: {data['verdict']}")
    emit(data, args.json, text)
    return 1 if (args.fail_on_regression and data["verdict"] == "REGRESSION") else 0


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------

SECRET_PATTERNS = [
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("private-key", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("generic-secret-assignment",
     re.compile(r"(?i)\b(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]")),
    ("bearer-token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{20,}")),
]
TODO_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")


def audit(root: Path, max_scan_bytes: int = 2_000_000) -> dict:
    root = Path(root)
    by_area: dict[str, dict] = {}
    by_ext: dict[str, int] = {}
    largest: list[tuple[int, str]] = []
    todos = {"TODO": 0, "FIXME": 0, "HACK": 0, "XXX": 0}
    secrets: list[dict] = []
    total_files = total_bytes = scanned = 0
    for rel, p in iter_files(root):
        try:
            size = p.stat().st_size
        except OSError:
            continue
        total_files += 1
        total_bytes += size
        area = rel.split("/")[0] if "/" in rel else "(root)"
        slot = by_area.setdefault(area, {"files": 0, "bytes": 0})
        slot["files"] += 1
        slot["bytes"] += size
        ext = p.suffix.lower() or "(none)"
        by_ext[ext] = by_ext.get(ext, 0) + 1
        largest.append((size, rel))
        if size > max_scan_bytes or ext in BINARY_EXTS:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        for m in TODO_RE.finditer(text):
            todos[m.group(1)] += 1
        for lineno, line in enumerate(text.splitlines(), 1):
            for name, pat in SECRET_PATTERNS:
                if pat.search(line):
                    # file + line + pattern name ONLY - never the value.
                    secrets.append({"file": rel, "line": lineno, "pattern": name})
    largest.sort(reverse=True)
    return {
        "root": str(root), "files": total_files, "bytes": total_bytes,
        "mb": round(total_bytes / 1e6, 3), "scanned_text_files": scanned,
        "by_area": dict(sorted(by_area.items())),
        "top_extensions": dict(sorted(by_ext.items(), key=lambda kv: -kv[1])[:15]),
        "largest_files": [{"file": f, "bytes": s, "human": human_bytes(s)}
                           for s, f in largest[:10]],
        "todo_counts": todos, "possible_secrets": secrets,
    }


def cmd_audit(args) -> int:
    root = find_root(Path(args.root) if args.root else None)
    data = audit(root)
    lines = [f"Rattle Turbo audit: {data['files']} files, {human_bytes(data['bytes'])} "
             f"({data['scanned_text_files']} text files scanned)", "", "By area:"]
    for area, s in data["by_area"].items():
        lines.append(f"  {area:<14} {s['files']:>7} files  {human_bytes(s['bytes'])}")
    lines += ["", "Largest files:"]
    lines += [f"  {f['human']:>10}  {f['file']}" for f in data["largest_files"]]
    lines += ["", f"TODO/FIXME/HACK/XXX: {data['todo_counts']}",
              f"Possible secrets (file:line only): {len(data['possible_secrets'])}"]
    lines += [f"  {s['file']}:{s['line']} [{s['pattern']}]" for s in data["possible_secrets"][:20]]
    emit(data, args.json, "\n".join(lines))
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="rattle-turbo",
        description="Rattle Turbo - Advanced Edition: faster workflow around the "
                    "verified Rattle core (which is left 100% untouched).")
    p.add_argument("--version", action="version", version=f"rattle-turbo {VERSION}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("--root", help="repo root (default: auto-detect from cwd)")
        sp.add_argument("--json", action="store_true", help="machine-readable JSON output")

    sp = sub.add_parser("doctor", help="check machine + toolchain readiness")
    common(sp); sp.set_defaults(func=cmd_doctor)

    sp = sub.add_parser("plan", help="incremental build/test plan from changed files")
    common(sp)
    sp.add_argument("--base", default="HEAD", help="git ref to diff against (default HEAD)")
    sp.add_argument("--files", action="append",
                    help="comma-separated changed files (repeatable); skips git")
    sp.set_defaults(func=cmd_plan)

    sp = sub.add_parser("fingerprint", help="parallel content-hash of the tree, with cache")
    common(sp)
    sp.add_argument("--jobs", type=int, default=0, help="worker threads (0 = CPU count, 1 = serial)")
    sp.add_argument("--no-cache", action="store_true", help="ignore and do not write the cache")
    sp.set_defaults(func=cmd_fingerprint)

    sp = sub.add_parser("check", help="run checks in parallel with per-check timing")
    common(sp)
    sp.add_argument("--jobs", type=int, default=0, help="parallel jobs (0 = CPU count)")
    sp.add_argument("--fail-fast", action="store_true", help="stop at first failure (serial)")
    sp.add_argument("--no-defaults", action="store_true", help="skip built-in checks")
    sp.add_argument("--cmd", action="append",
                    help="custom check, repeatable; optionally name=command")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("bench", help="time a command N times: bench --runs 5 -- <command>")
    common(sp)
    sp.add_argument("--runs", type=int, default=5)
    sp.add_argument("--warmup", type=int, default=1)
    sp.add_argument("--out", help="save JSON report to this path")
    sp.add_argument("command", nargs=argparse.REMAINDER, help="command after --")
    sp.set_defaults(func=cmd_bench)

    sp = sub.add_parser("bench-compare", help="compare two bench JSON reports")
    sp.add_argument("old"); sp.add_argument("new")
    sp.add_argument("--threshold", type=float, default=5.0,
                    help="%% change needed to call it a regression/improvement (default 5)")
    sp.add_argument("--fail-on-regression", action="store_true",
                    help="exit 1 when the verdict is REGRESSION (for CI)")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_bench_compare)

    sp = sub.add_parser("audit", help="repo health: areas, largest files, TODOs, secret scan")
    common(sp); sp.set_defaults(func=cmd_audit)

    sp = sub.add_parser("version", help="print version")
    sp.set_defaults(func=lambda a: (print(f"rattle-turbo {VERSION}"), 0)[1])
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if getattr(args, "command", None) and isinstance(args.command, list) \
            and args.command and args.command[0] == "--":
        args.command = args.command[1:]
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
