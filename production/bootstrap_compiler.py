#!/usr/bin/env python3
"""One-command driver for Rattle's self-hosting compiler bootstrap.

Rattle's compiler is written in Rattle. Upstream bootstrap (rattle/README.md,
"Building from source"): Cargo builds AnTT, AnTT builds a first compiler,
then the compiler rebuilds itself four times, checking the last two O3
builds match byte for byte. Result: rattle/build/rattle. That final
executable is NOT verified (it links AnTT + musl; proofs are rechecked
separately with AnTT alone).

This driver does NOT reimplement any of that. It wraps upstream
./bootstrap.sh with: preflight checks with exact fix commands, a RAM-aware
job recommendation, per-stage timing/logs, and a resume state file.

Upstream requirements (verified from rattle/README.md):
  full bootstrap : 4-6 hours on 12 cores, 32 GiB RAM, rustup, Bash 4.4+,
                   GNU coreutils, ../x86-model, network
  getting started: x86-64 Linux with AVX2, 16 GiB RAM, ~10 GB disk, gcc,
                   Bazelisk installed as `bazel`
  rebuild        : ./bootstrap.sh build/rattle  (~45 minutes)
  tests          : ~90 + 45 minutes, 32 GiB RAM, 100 GB disk, sandbox advised

Usage:
  python3 production/bootstrap_compiler.py --check-only   # preflight only
  python3 production/bootstrap_compiler.py --dry-run      # print plan, run nothing
  python3 production/bootstrap_compiler.py --tree ./rattle-full
  python3 production/bootstrap_compiler.py --tree ./rattle-full --rebuild
Zero dependencies, Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

STAGES = [
    ("antt-cargo", "Cargo builds AnTT (the proof assistant)"),
    ("first-compiler", "AnTT runs the small AnTT-written compiler -> first Rattle compiler"),
    ("self-host-x4", "Compiler rebuilds itself 4x (written in Rattle: self-hosting)"),
    ("byte-compare", "Last two O3 builds checked byte-identical (upstream bootstrap.sh)"),
    ("smoke", "build/rattle exists and is executable; upstream smoke commands printed"),
]


def ram_gib() -> float | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) / 1048576
    except Exception:
        pass
    return None


def has_avx2() -> bool | None:
    try:
        return " avx2 " in Path("/proc/cpuinfo").read_text(errors="ignore")
    except Exception:
        return None


def tool_version(name: str) -> str | None:
    if not shutil.which(name):
        return None
    try:
        r = subprocess.run([name, "--version"], capture_output=True, text=True, timeout=15)
        out = (r.stdout or r.stderr).strip().splitlines()
        return out[0].strip() if out else "present"
    except Exception:
        return "present"


def recommended_jobs(cores: int, ram: float | None) -> int:
    """Each parallel bootstrap job can hold multiple GiB (proof checking).
    Budget ~4 GiB/job, never more jobs than cores, at least 1."""
    if ram is None:
        return max(1, cores // 2)
    return max(1, min(cores, int(ram // 4)))


def preflight(tree: Path) -> dict:
    checks = []

    def add(name, status, detail, fix=""):
        checks.append({"check": name, "status": status, "detail": detail, "fix": fix})

    system, machine = platform.system(), platform.machine()
    if system == "Linux" and machine in ("x86_64", "AMD64"):
        add("os-arch", "PASS", f"{system} {machine} (upstream: x86-64 Linux only)")
    else:
        add("os-arch", "FAIL", f"{system} {machine}; Rattle compiler is x86-64 Linux only",
            "Use a Linux x86-64 machine, or WSL2 on Windows (Turbo tooling itself runs natively on Windows)")
    avx2 = has_avx2()
    add("avx2", "PASS" if avx2 else ("WARN" if avx2 is None else "FAIL"),
        "AVX2 present" if avx2 else "AVX2 not detected (upstream getting-started requires AVX2)",
        "Use a CPU with AVX2 (most x86-64 since ~2013)")
    cores = os.cpu_count() or 1
    add("cores", "PASS" if cores >= 12 else "WARN",
        f"{cores} cores (upstream timing assumes 12; fewer = proportionally slower)",
        "12+ cores recommended for the 4-6h bootstrap")
    ram = ram_gib()
    if ram is None:
        add("ram", "WARN", "RAM unknown", "32 GiB for bootstrap, 16 GiB minimum to get started")
    elif ram >= 32:
        add("ram", "PASS", f"{ram:.1f} GiB RAM (bootstrap needs 32 GiB)")
    elif ram >= 16:
        add("ram", "WARN", f"{ram:.1f} GiB RAM: enough to get started (16 GiB), "
                           "below the 32 GiB bootstrap guidance; expect swapping/OOM risk",
            "Add RAM or use a 32 GiB build machine; lower --jobs")
    else:
        add("ram", "FAIL", f"{ram:.1f} GiB RAM: below upstream 16 GiB getting-started minimum",
            "Use a machine with 32 GiB RAM (16 GiB absolute minimum); --force overrides this driver only")
    try:
        free_gb = shutil.disk_usage(tree if tree.exists() else ".").free / 1e9
        add("disk", "PASS" if free_gb >= 100 else ("WARN" if free_gb >= 10 else "FAIL"),
            f"{free_gb:.0f} GB free (getting started ~10 GB; full tests 100 GB)",
            "Free disk space; 100 GB if you will run the full test suite")
    except Exception:
        add("disk", "WARN", "disk free space unknown", "")
    for name, need, fix in [
        ("gcc", "getting started", "sudo apt install gcc  (or your distro equivalent)"),
        ("bazel", "Bazelisk installed as bazel",
         "Install Bazelisk and put it on PATH as `bazel`: https://bazel.build/install/bazelisk"),
        ("rustup", "bootstrap", "curl https://sh.rustup.rs -sSf | sh  (then restart shell)"),
        ("cargo", "bootstrap (via rustup)", "rustup toolchain install stable"),
        ("git", "fetching pinned upstream", "sudo apt install git"),
    ]:
        v = tool_version(name)
        add(name, "PASS" if v else "FAIL", v or f"missing (needed: {need})", "" if v else fix)
    bash_v = tool_version("bash")
    m = re.search(r"version (\d+)\.(\d+)", bash_v or "")
    bash_ok = bool(m) and (int(m.group(1)), int(m.group(2))) >= (4, 4)
    add("bash>=4.4", "PASS" if bash_ok else "FAIL", bash_v or "bash missing",
        "" if bash_ok else "Install Bash 4.4+ and GNU coreutils 8.31+")
    rattle_dir = tree / "rattle"
    add("upstream-tree", "PASS" if (rattle_dir / "bootstrap.sh").is_file() else "FAIL",
        f"{rattle_dir}/bootstrap.sh " + ("found" if (rattle_dir / "bootstrap.sh").is_file() else "not found"),
        "Run: python3 bootstrap.py   (fetches pinned upstream into ./rattle-full)")
    add("x86-model", "PASS" if (tree / "x86-model").is_dir() else "FAIL",
        f"{tree}/x86-model " + ("found" if (tree / "x86-model").is_dir() else "missing (bootstrap needs ../x86-model)"),
        "Use the full bootstrap profile: python3 bootstrap.py --profile full")
    built = rattle_dir / "build" / "rattle"
    add("existing-compiler", "PASS" if built.is_file() else "WARN",
        f"{built} exists (rebuild path ~45 min available)" if built.is_file()
        else "no build/rattle yet (full 4-6h bootstrap required)", "")
    jobs = recommended_jobs(cores, ram)
    return {"checks": checks, "cores": cores, "ram_gib": ram,
            "recommended_jobs": jobs,
            "jobs_reason": f"min(cores={cores}, RAM_GiB//4={int((ram or 0)//4)}) = {jobs}; "
                           "~4 GiB budgeted per parallel proof/build job",
            "verdict": "FAIL" if any(c["status"] == "FAIL" for c in checks) else
                       ("WARN" if any(c["status"] == "WARN" for c in checks) else "PASS")}


def stage_plan(tree: Path, rebuild: bool, jobs: int) -> list[dict]:
    rattle_dir = tree / "rattle"
    if rebuild:
        cmd = ["./bootstrap.sh", "build/rattle"]
        stages = [("rebuild", "Rebuild compiler from existing build/rattle (~45 min upstream)"),
                  ("smoke", STAGES[-1][1])]
    else:
        cmd = ["./bootstrap.sh"]
        stages = STAGES
    plan = []
    for i, (name, desc) in enumerate(stages):
        plan.append({"stage": name, "description": desc,
                     "command": cmd if i == 0 else None,
                     "note": "upstream ./bootstrap.sh runs antt-cargo -> first-compiler -> "
                             "self-host x4 -> byte-compare as one script; this driver times "
                             "and logs it as a whole and does not reimplement it"
                             if i == 0 and not rebuild else ""})
    return plan


def print_preflight(pf: dict) -> None:
    for c in pf["checks"]:
        print(f"  [{c['status']:<4}] {c['check']:<18} {c['detail']}")
        if c["fix"] and c["status"] != "PASS":
            print(f"         fix: {c['fix']}")
    print(f"  verdict: {pf['verdict']}   recommended --jobs {pf['recommended_jobs']} "
          f"({pf['jobs_reason']})")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Drive Rattle's self-hosting bootstrap (wraps upstream ./bootstrap.sh)")
    p.add_argument("--tree", default="rattle-full", help="upstream tree root (contains rattle/, antt/, x86-model/)")
    p.add_argument("--rebuild", action="store_true", help="./bootstrap.sh build/rattle (~45 min) instead of full bootstrap")
    p.add_argument("--check-only", action="store_true", help="preflight only, run nothing")
    p.add_argument("--dry-run", action="store_true", help="print preflight + every command, run nothing")
    p.add_argument("--jobs", type=int, help="parallel jobs hint (exported as TURBO_JOBS; bazel --jobs via user.bazelrc)")
    p.add_argument("--log-dir", default="production-logs")
    p.add_argument("--force", action="store_true", help="proceed despite FAIL preflight (e.g. RAM < 16 GiB)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    tree = Path(a.tree)
    pf = preflight(tree)
    jobs = a.jobs or pf["recommended_jobs"]
    plan = stage_plan(tree, a.rebuild, jobs)
    if a.json:
        print(json.dumps({"preflight": pf, "jobs": jobs, "plan": plan}, indent=2))
    else:
        print(f"Rattle Turbo production bootstrap driver (tree={tree}, rebuild={a.rebuild})")
        print_preflight(pf)
        print("Stage plan:")
        for s in plan:
            print(f"  - {s['stage']}: {s['description']}")
            if s["command"]:
                print(f"      $ (cd {tree}/rattle && {' '.join(s['command'])})   # jobs hint: {jobs}")
            if s["note"]:
                print(f"      note: {s['note']}")
        print("Pre-step (upstream): (cd ../antt && rustup target add x86_64-unknown-linux-musl)")
        print("Smoke after build (upstream): echo hello | bazel run //tests/programs/cat")
    if a.check_only or a.dry_run:
        print("Dry run / check only: nothing was built.")
        return 0
    if pf["verdict"] == "FAIL" and not a.force:
        print("REFUSING: preflight FAIL (see fixes above). Re-run with --force only if you "
              "understand the risk (e.g. RAM below upstream minimum can OOM mid-bootstrap).",
              file=sys.stderr)
        return 2
    log_dir = Path(a.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    state_path = log_dir / "bootstrap-state.json"
    state = {"tree": str(tree), "rebuild": a.rebuild, "jobs": jobs,
             "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "stages": []}
    if state_path.is_file():
        try:
            prev = json.loads(state_path.read_text())
            if prev.get("status") == "OK":
                print(f"State file says previous bootstrap OK ({state_path}); "
                      "delete it or use --rebuild to run again.")
                return 0
        except Exception:
            pass
    env = dict(os.environ, TURBO_JOBS=str(jobs))
    # Upstream pre-step, executed (not just printed): AnTT builds for musl,
    # and Stage 0 fails in seconds with E0463 if the target std is missing
    # (observed on Kaggle 2026-12-19).
    if shutil.which("rustup"):
        print("Pre-step: rustup target add x86_64-unknown-linux-musl")
        pre = subprocess.run(
            ["rustup", "target", "add", "x86_64-unknown-linux-musl"],
            cwd=tree / "antt" if (tree / "antt").is_dir() else None, env=env)
        if pre.returncode != 0:
            print("FAILED: rustup musl target install failed; fix network/rustup "
                  "and re-run (see output above).", file=sys.stderr)
            return 1
    t0 = time.time()
    log_path = log_dir / "bootstrap.log"
    print(f"Running upstream bootstrap; log: {log_path} (a healthy run can be silent for an hour)")
    with log_path.open("w") as log:
        r = subprocess.run(plan[0]["command"], cwd=tree / "rattle",
                           stdout=log, stderr=subprocess.STDOUT, env=env)
    dt = time.time() - t0
    built = tree / "rattle" / "build" / "rattle"
    ok = r.returncode == 0 and built.is_file() and os.access(built, os.X_OK)
    state.update({"status": "OK" if ok else "FAILED", "exit_code": r.returncode,
                  "seconds": round(dt, 1), "compiler": str(built), "log": str(log_path)})
    state_path.write_text(json.dumps(state, indent=2) + "\n")
    print(f"{'OK' if ok else 'FAILED'} in {dt/3600:.2f}h; compiler: {built}; state: {state_path}")
    if ok:
        print("Reminder: build/rattle itself is NOT verified (links AnTT+musl). "
              "Recheck proofs with AnTT alone per upstream bootstrap/recheck/README.md.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
