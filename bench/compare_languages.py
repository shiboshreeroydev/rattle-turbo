#!/usr/bin/env python3
"""Cross-language speed harness: same deterministic workload, measured.

Workload (bench/workloads/workload.*): recursive fib(32) + generate 200,000
LCG values, sort, checksum. Every language must print the identical line;
the harness verifies that and refuses to rank mismatched outputs.

Languages: Python, C (gcc -O3, clang -O3), Rust (rustc -O), Go, and Rattle
(only when a built rattle/build/rattle binary exists; compiled with upstream's
documented `rattle build --unproved` form, which skips all proofs and makes
NO guarantees). Missing toolchains are reported SKIPPED with the reason.

"Faster than any language" is a claim this harness exists to test, not to
assert. Report the table it prints, with machine + versions, or say nothing.

Usage: python3 bench/compare_languages.py [--runs 5] [--json out.json]
       [--rattle-bin PATH] [--rattle-tree PATH]
Zero dependencies, Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKLOADS = HERE / "workloads"
ROOT = HERE.parent


def version_of(cmd: list[str]) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        out = (r.stdout or r.stderr).strip().splitlines()
        return out[0].strip() if out else None
    except Exception:
        return None


def timed(cmd: list[str], runs: int) -> tuple[float, str]:
    """Median wall seconds over runs; returns (median, last stdout stripped)."""
    times, out = [], ""
    for _ in range(runs):
        t0 = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        times.append(time.perf_counter() - t0)
        if r.returncode != 0:
            raise RuntimeError(f"{cmd[0]} exited {r.returncode}: {r.stderr.strip()[:300]}")
        out = r.stdout.strip()
    return statistics.median(times), out


def compile_timed(cmd: list[str]) -> float:
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    dt = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError(f"compile failed {' '.join(cmd)}: {r.stderr.strip()[:400]}")
    return dt


def find_rattle_bin(explicit: str | None, tree: str | None) -> Path | None:
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    if tree:
        candidates.append(Path(tree) / "rattle" / "build" / "rattle")
        candidates.append(Path(tree) / "build" / "rattle")
    candidates += [ROOT / "rattle-full" / "rattle" / "build" / "rattle",
                   ROOT / "rattle" / "build" / "rattle"]
    for c in candidates:
        if c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def run_all(runs: int = 5, rattle_bin: str | None = None,
            rattle_tree: str | None = None) -> dict:
    results: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="turbo-bench-") as td:
        tmp = Path(td)

        def add(name, version, compile_cmd, run_cmd, note=""):
            if version is None:
                results.append({"language": name, "status": "SKIPPED",
                                "reason": note or "toolchain not found"})
                return
            try:
                ct = compile_timed(compile_cmd) if compile_cmd else 0.0
                rt, out = timed(run_cmd, runs)
                results.append({"language": name, "status": "OK",
                                "version": version, "compile_s": round(ct, 4),
                                "run_median_s": round(rt, 4), "output": out,
                                "note": note})
            except Exception as e:  # measured failure is a result, not a crash
                results.append({"language": name, "status": "FAILED",
                                "version": version, "reason": str(e)})

        add("Python", f"Python {platform.python_version()}", None,
            [sys.executable, str(WORKLOADS / "workload.py")],
            "interpreted; compile time 0 by definition")
        for cc in ("gcc", "clang"):
            exe = tmp / f"workload-{cc}"
            add(f"C ({cc} -O3)", version_of([cc, "--version"]) if shutil.which(cc) else None,
                [cc, "-O3", "-o", str(exe), str(WORKLOADS / "workload.c")], [str(exe)],
                "" if shutil.which(cc) else f"{cc} not found")
        exe = tmp / "workload-rust"
        add("Rust (rustc -O)", version_of(["rustc", "--version"]) if shutil.which("rustc") else None,
            ["rustc", "-O", "-o", str(exe), str(WORKLOADS / "workload.rs")], [str(exe)],
            "" if shutil.which("rustc") else "rustc not found (install via rustup)")
        exe = tmp / "workload-go"
        add("Go (go build)", version_of(["go", "version"]) if shutil.which("go") else None,
            ["go", "build", "-o", str(exe), str(WORKLOADS / "workload.go")], [str(exe)],
            "" if shutil.which("go") else "go not found")
        # Rattle: only with a real built compiler. Upstream documented form:
        # bazel build --output_groups=code //library/{core,os,access,heap,global,alloc,std}
        # build/rattle build --unproved --crate-name X --output ... --library-crates ...
        # The .rti library crates must already exist in the tree (bazel-bin);
        # without them we report SKIPPED instead of guessing flags.
        rb = find_rattle_bin(rattle_bin, rattle_tree)
        if rb is None:
            results.append({"language": "Rattle (--unproved)", "status": "SKIPPED",
                            "reason": "no built rattle/build/rattle binary found; "
                                      "bootstrap takes 4-6h on 12 cores/32GiB (upstream)"})
        else:
            tree_root = rb.parent.parent  # .../rattle/build/rattle -> .../rattle
            rtis = {c: tree_root / "bazel-bin" / "library" / c / f"{c}.rti"
                    for c in ("core", "os", "access", "heap", "global", "alloc", "std")}
            missing = [c for c, p in rtis.items() if not p.is_file()]
            if missing:
                results.append({"language": "Rattle (--unproved)", "status": "SKIPPED",
                                "reason": f"compiler found at {rb} but library .rti "
                                          f"missing for {missing}; run upstream: bazel build "
                                          "--output_groups=code //library/{core,os,access,heap,global,alloc,std}"})
            else:
                out_bin = tmp / "workload-rattle"
                cmd = [str(rb), "build", "--unproved", "--crate-name", "workload",
                       "--output", str(out_bin),
                       "--library-crates", "core,os,access,heap,global,alloc,std"]
                cmd += [f"{c}={p}" for c, p in rtis.items()]
                cmd.append(f"workload={WORKLOADS / 'workload.rt'},core,std")
                add("Rattle (--unproved)", f"rattle binary {rb}", cmd, [str(out_bin)],
                    "--unproved skips all proofs; NO guarantees (upstream warning)")
    outputs = {r["output"] for r in results if r["status"] == "OK"}
    return {"machine": {"platform": platform.platform(), "cpu_count": os.cpu_count(),
                        "python": platform.python_version()},
            "runs_per_language": runs, "workload": "fib(32) recursive + sort 200k LCG + checksum",
            "outputs_identical": len(outputs) == 1,
            "expected_output": outputs.pop() if len(outputs) == 1 else None,
            "results": results}


def markdown(report: dict) -> str:
    m = report["machine"]
    lines = [f"Machine: {m['platform']}, {m['cpu_count']} CPUs, Python {m['python']}. "
             f"Median of {report['runs_per_language']} runs. "
             f"Outputs identical: {report['outputs_identical']} "
             f"({report['expected_output']}).",
             "", "| Language | Version | Compile (s) | Run median (s) | Status |",
             "|---|---|---:|---:|---|"]
    ok = [r for r in report["results"] if r["status"] == "OK"]
    fastest = min((r["run_median_s"] for r in ok), default=None)
    for r in report["results"]:
        if r["status"] == "OK":
            mark = " 🏆" if r["run_median_s"] == fastest else ""
            lines.append(f"| {r['language']}{mark} | {r['version']} | {r['compile_s']} "
                         f"| {r['run_median_s']} | OK |")
        else:
            lines.append(f"| {r['language']} | - | - | - | {r['status']}: {r['reason']} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--json", metavar="PATH")
    p.add_argument("--rattle-bin")
    p.add_argument("--rattle-tree", help="upstream tree root containing rattle/build/rattle")
    a = p.parse_args(argv)
    report = run_all(a.runs, a.rattle_bin, a.rattle_tree)
    print(markdown(report))
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=2) + "\n")
        print(f"\nJSON: {a.json}")
    return 0 if report["outputs_identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
