# Rattle Turbo v2.0.0 — Production Pack: honest readiness

User goal: production-level usable, compiler built with the language
itself, compile with it, faster than any programming language.
This document separates what is **true and measured** from what upstream
itself says is **not ready**. No claim below outruns its evidence.

## The self-hosting compiler (true, upstream)

Rattle's compiler is written in Rattle. Upstream bootstrap
(`rattle/README.md`, "Building from source", pinned commit `3237c1496`):

1. Cargo builds **AnTT** (the proof assistant).
2. AnTT runs a small compiler written in AnTT → first Rattle compiler.
3. The compiler **rebuilds itself four times**; the last two O3 builds are
   checked **byte-identical**.
4. Result: `rattle/build/rattle`. Rebuild after edits:
   `./bootstrap.sh build/rattle` (~45 minutes).

`production/bootstrap_compiler.py` drives exactly this: preflight with
fix commands, RAM-aware `--jobs` (`min(cores, RAM_GiB/4)`), stage
timing/logs, resume state, `--dry-run`/`--check-only`. It wraps upstream
`./bootstrap.sh`; it does not reimplement or weaken it.

Requirements (upstream): full bootstrap **4–6 hours on 12 cores,
32 GiB RAM**, rustup, Bash 4.4+, GNU coreutils, `../x86-model`, network.
Getting started: **x86-64 Linux with AVX2, 16 GiB RAM, ~10 GB disk, gcc,
Bazelisk as `bazel`**. Full tests: ~90 + 45 minutes, 32 GiB, 100 GB disk,
sandbox recommended. On Windows use **WSL2** for the compiler; Turbo
tooling itself runs natively on Windows.

The authoring VM (4 cores, 7.8 GiB, no bazel/rustc) cannot bootstrap the
compiler, so **no bootstrap was run for this release** and no Rattle
binary timings exist yet. `production/Dockerfile` +
`docker-compose.yml` are therefore labelled **UNTESTED** definitions for
a suitable build machine.

## Production readiness scorecard

| Area | Verdict | Evidence |
|---|---|---|
| Self-hosting compiler | ✅ READY (upstream) | Bootstrap above; byte-identical last two O3 builds |
| Verified backend | ✅ theorem exists | Backend proves MIR→x86 preservation on the formal x86/Linux model; proofs recheckable with AnTT alone (`bootstrap/recheck`) |
| Final `rattle` executable | ❌ NOT verified | Links AnTT + musl; upstream states this explicitly |
| Security audit | ❌ NOT audited | "Research preview. Not maintained and not accepting contributions." Known holes in upstream threat model; frontend (source→MIR) is trusted |
| Untrusted/malicious code | ❌ DO NOT USE | Upstream warning; hostile build files/forged caches not defended; `--unproved` can corrupt memory even from safe code |
| Platform | ⚠️ x86-64 Linux only | No glibc, no other targets yet; Windows via WSL2 |
| Language/stdlib | ⚠️ incomplete | Upstream GUIDE lists what is missing; no package registry, monorepo/Bazel assumed |
| Runtime aborts | ⚠️ possible | Verified program can still abort on stack/heap exhaustion; backend theorem allows stack overflow at any call |
| Packaging/release | ✅ Turbo v2 | `production/package_release.py`: tar.gz + `SHA256SUMS` + SBOM-lite + `install.sh`, honest labels baked in |
| Build caching | ✅ Turbo v2 | `production/turbo.bazelrc` → copy to `rattle/user.bazelrc` (upstream try-imports it); private trusted cache only |

**Production verdict:** suitable today for research, evaluation, and
internal experiments on trusted code with pinned commits and proof
rechecking. **Not production-safe** as a general deployment compiler for
untrusted code, and not a drop-in Rust replacement. Anyone selling it as
either is overselling upstream's own claims.

## Deployment checklist

1. Pin upstream commit (`upstream.lock.json`); never float on `main`.
2. Bootstrap on 12+ cores / 32 GiB; keep `production-logs/` + state file.
3. Recheck backend proofs with AnTT alone before any verified claim.
4. Run upstream tests in a sandbox (they run unverified programs).
5. Bazel/AnTT caches: private, trusted volume only — never shared.
6. `--unproved` artifacts never ship; it is an iteration speed tool with
   no guarantees.
7. Package with `package_release.py`; verify `sha256sum -c SHA256SUMS`;
   keep LICENSE/NOTICE and the research-preview warning in the tarball.
8. Budget stack/heap headroom; verified ≠ cannot abort.

## Speed: measured, not claimed

Same deterministic workload in every language (`bench/workloads/`:
recursive fib(32) + sort 200,000 LCG values + checksum; identical output
`fib=2178309 checksum=512352152` verified). Harness:
`bench/compare_languages.py`. Measured 2026-12-19, 4-CPU Linux VM,
median of 5 runs (`bench/results-2026-12-19.json`):

| Language | Version | Compile (s) | Run median (s) | Status |
|---|---|---:|---:|---|
| Python | Python 3.12.3 | 0.0 | 0.5303 | OK |
| C (gcc -O3) 🏆 | gcc 13.3.0 | 0.1713 | 0.0494 | OK |
| C (clang -O3) | clang 23.1.8 | 0.1339 | 0.0533 | OK |
| Rust (rustc -O) | - | - | - | SKIPPED: rustc not found |
| Go | - | - | - | SKIPPED: go not found |
| Rattle (--unproved) | - | - | - | SKIPPED: no built compiler (4–6h bootstrap) |

So on this workload/machine: **C/gcc is fastest measured** (~10.7× Python
run time). Rattle has **no measured number yet** — "faster than any
programming language" is therefore **not claimed**. Run the harness on
the bootstrap machine; it auto-detects `rattle/build/rattle` and compiles
the workload with upstream's documented `--unproved` form.

Upstream's own claims (attributed, preliminary, not ours): goal of 10×
faster debug builds than Rust and <100 ms incremental edit→binary;
self-hosted O3 backend "competitive with LLVM O3"; verified zlib ~1.5×
libdeflate in their preliminary benchmark. Turbo v1 workflow speedups
(fingerprint ~160× warm cache, parallel check 2.9×) are in
`docs/ADVANCED.md`.

## Example program

`examples/turbo-hello/` mirrors upstream `tests/programs/hello` syntax.
**UNCOMPILED** here; its README gives the exact `bazel test` command to
prove+run it after bootstrap. Proved programs need AnTT contracts — read
upstream `skills/rattle/SKILL.md` before writing `.rt`.
