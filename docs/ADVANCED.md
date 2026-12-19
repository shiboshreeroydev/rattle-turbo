# Rattle Turbo — Advanced Edition: what was added and why

By Shiboshree Roy. Advanced Edition based on
[anthropics/rattle](https://github.com/anthropics/rattle) at pinned commit
`3237c1496bb7566637d2bacf51c67d8c984d4e56` (Apache-2.0; original credit,
`LICENSE` and `NOTICE` preserved). This is a standalone repository, not a
GitHub fork. For v2.0.0 production packaging, the self-hosting bootstrap
driver, readiness scorecard and measured cross-language benchmarks, see
[`PRODUCTION.md`](PRODUCTION.md).

## The honest design decision

Rattle is not a normal codebase you "optimise" by editing hot paths:

- The compiler is **verified** and bootstraps from AnTT; upstream says
  building it from source takes **4–6 hours on 12 cores with 32 GiB RAM**,
  rebuilding from an existing compiler ~45 minutes, and the full test
  suite ~90 + 45 minutes.
- Editing verified compiler/proof code without redoing the proofs destroys
  the exact property Rattle exists for. Any "faster compiler" claim from
  such an edit would be unverified and misleading.

So the Advanced Edition leaves the verified core **100% untouched** and
makes everything *around* it faster and more advanced: getting the code,
knowing whether your machine can build it, building/testing only what
changed, hashing/auditing the tree, running checks in parallel, and
benchmarking with regression detection. Those are real, measured wins on
the workflow every user actually repeats daily.

## What's added

| File | Purpose |
|---|---|
| `bootstrap.py` (+ `.sh` / `-windows.bat`) | Fetch pinned upstream (blobless partial clone, sparse profiles, parallel `--jobs`), verify HEAD == pin, apply overlay, run `doctor`. `--dry-run` prints everything, clones nothing. |
| `upstream.lock.json` | The pin: repo, commit, license, date. |
| `tools/turbo/rattle_turbo.py` | The `rattle-turbo` CLI (below). Python 3.10+, zero dependencies, Windows + Linux. |
| `tools/turbo/test_rattle_turbo.py` | Unit tests (planner, cache, bench stats/compare, audit, doctor shape, bootstrap dry-run). |
| `.github/workflows/turbo-ci.yml` | Fast CI: Python 3.10/3.12, tests + doctor + plan + bootstrap dry-run + fingerprint + audit. |
| `run-turbo-windows.bat`, `Makefile.turbo` | One-click / make entry points. Upstream has no root Makefile or `.github`, so nothing is overwritten. |
| `.gitignore` | Root ignore for Turbo artefacts only (upstream has no root `.gitignore`; subfolder ones are untouched). |
| `assets/rattle-turbo-logo.svg` | Original logo (snake + rattle + lightning). No Anthropic assets. |
| `README.md` | Advanced Edition header + the **entire original upstream README** below it. |
| `LICENSE`, `NOTICE` | Exact upstream copies for Apache-2.0 attribution. |

### CLI commands

- `doctor` — OS/CPU/RAM/disk, python/git/bazel(bazelisk)/rustc/cargo/
  rustup/clang/gcc/lake presence + versions, `rattle/build/rattle`
  presence, actionable hints (incl. "Windows → use WSL2 for the compiler",
  RAM/disk thresholds from upstream's own requirements). `--json`.
- `plan` — incremental planner. `--base <ref>` (git diff + staged +
  untracked) or `--files a,b,c`. Maps paths to areas (rattle / antt /
  x86-model / skills / docs / turbo / other) and emits the minimal
  commands: narrow Bazel targets inferred from the path
  (`rattle/library/std/...` → `bazel test //library/std/...`,
  `rattle/compiler/...` → `//compiler:proved //compiler:verdicts`),
  `cargo test` for AnTT, `lake build` for the x86 model, unit tests for
  Turbo, and **nothing** for docs/skills-only changes. `--json`.
- `fingerprint` — parallel blake2b content hash of the tree with a
  persistent cache (`.rattle-turbo-cache.json`, gitignored); warm runs
  skip unchanged files by size+mtime. Reports files, MB, seconds,
  files/s, cache hits, and a whole-tree digest. `--jobs N`, `--no-cache`,
  `--json`.
- `check` — parallel shell checks (job pool = CPU count) with per-check
  timing and a fail summary; `--fail-fast`, repeatable `--cmd name=...`,
  plus built-in checks that work anywhere. `--json`.
- `bench` / `bench-compare` — time a command N times with warmup;
  min/median/mean/p95/max; save JSON; compare two reports with % change,
  speedup, and a REGRESSION / IMPROVEMENT / NO SIGNIFICANT CHANGE verdict
  (`--fail-on-regression` for CI).
- `audit` — files/bytes by area, top extensions, largest files,
  TODO/FIXME/HACK/XXX counts, possible-secret scan reporting **file+line
  and pattern name only, never the secret value**. `--json`.
- `version`, `--help`.

## Measured benchmarks

Measured 2026-12-19 in a Linux VM, **4 CPUs**, Python 3.12.3.

### On the real upstream tree (primary numbers)

Upstream at the pinned commit is **59,151 files / 959 MB** working tree
(verified by full clone). Turbo's fingerprint hashes 57,836 files /
652.8 MB of that (it skips `.git`, symlinks, and build-output dirs).
Hashing/reading only — no upstream code was executed.

| Operation | Result |
|---|---:|
| Fingerprint cold, serial `--jobs 1 --no-cache` | 62.65 s (923 files/s) |
| Fingerprint cold, parallel `--jobs 4 --no-cache` | 24.14 s (2,396 files/s) — **2.6×** |
| Fingerprint cold, writing cache `--jobs 4` | 18.96 s (OS file cache warm) |
| Fingerprint warm, 57,836/57,836 cache hits | 0.39 s, repeat 0.34 s — **~48× vs cold-with-cache, ~160× vs cold serial** |

All runs produced the identical tree digest (`99baffaf…`), proving
parallel + cached hashing is exact, not approximate. This is the
"did anything in this 959 MB tree change?" question answered in
0.4 seconds instead of a minute — or instead of blindly rebuilding.

### On a smaller tree (secondary, for scale)

A real 781-file / 32.2 MB source tree in the same VM:

| Operation | Result |
|---|---:|
| Fingerprint cold, serial `--jobs 1 --no-cache` | 0.1122 s (6,959 files/s) |
| Fingerprint cold, parallel `--jobs 4 --no-cache` | 0.0713 s (10,949 files/s) — **1.6×** |
| Fingerprint warm, 781/781 cache hits | 0.0034 s — **~28× vs cold-with-cache** |
| `check`, 6 × 0.3 s checks, `--jobs 1` → `--jobs 4` | 1.97 s → 0.68 s — **2.9×** |
| `plan` on docs-only change | "No compiler build needed" in well under a second, vs. a multi-hour bootstrap / ~90 min suite if you build blindly |

Reproduce on your tree with
`python3 tools/turbo/rattle_turbo.py fingerprint [--jobs 1] [--no-cache]`.

## Why this is faster than raw upstream, in workflow terms

1. **Getting the code**: blobless partial clone + sparse profiles fetch
   only what you need first; the pin guarantees 100% the same upstream.
2. **Not building what didn't change**: `plan` turns "run everything"
   (hours) into the narrow target for the area you touched — or nothing
   at all for docs/skills/Turbo changes.
3. **Knowing before you start**: `doctor` catches missing Bazelisk/rustup,
   low RAM/disk, and "compiler not built yet" in seconds instead of
   failing an hour into a bootstrap.
4. **Change detection**: warm `fingerprint` answers "what changed in this
   huge tree?" in milliseconds via cache + tree digest.
5. **Parallel checks + benchmark regression gates** instead of serial
   shell loops and eyeballing timings.

## v3.0.0 insight tooling

Grounded in upstream docs read plain (never executed):
`rattle/docs/GUIDE.md` ("What is missing": no `static mut`/`union`/
`asm!`/proc-macros/package manager, incomplete stdlib, most library
modules proven safe but without functional contracts, unverified FFI,
incomplete proof generation, no debug line tables),
`rattle/docs/THREAT_MODEL.md` (trusted base: AnTT kernel/elaborator,
front end, MIR/logic definitions, x86+Linux model, driver, the
unverified `rattle` executable, Bazel+caches; verified programs can
still abort on resources), `antt/docs/tooling.md`,
`antt/docs/parallelism.md` (per-definition tasks, content-addressed
verifying traces; `antt check -j N` default up to 8), and
`antt/docs/slow-checks.md` (50M-step task limit, 8 GiB/task memory,
tactic limits — measure again before engineering).

- `contracts`: heuristic coverage scan; upstream numbers in README.
  Use it to find where functional contracts are missing (GUIDE's own
  gap) — e.g. `rattle/tests` 9.9% vs `rattle/examples` 81.8%.
- `catalog` / `deps`: navigate 5 examples + 58 test programs and the
  2,817-target Bazel graph without running Bazel.
- `report` / `watch`: dashboard + change->plan loop for daily work.
- `.vscode/` + pre-commit + governance files; Bangla README;
  `docs/WSL2-BUILD.md`; `production/healthcheck.py`.

## Honest limits

- The verified compiler, AnTT and x86 model are unchanged upstream code;
  Turbo does not make the verified core itself compile or prove faster,
  and no such claim is made anywhere in this repo.
- Upstream is a research preview: not security audited, not maintained,
  x86-64 Linux only, incomplete language/stdlib. All upstream warnings
  apply unchanged.
- This standalone repo does not vendor all of upstream (**59,151 files,
  959 MB** working tree at the pinned commit — verified by full clone); `bootstrap.py` fetches the pinned commit exactly. If you
  need a fully vendored copy, run bootstrap and commit the result in
  your own repo — mind the size.
- `plan`'s Bazel targets are inferred from paths; for unusual layouts,
  narrow further by hand. `audit`'s secret scan is pattern-based:
  a clean result is not a security audit.
- Fingerprint cache trusts size+mtime for unchanged files (standard
  build-cache behaviour); use `--no-cache` for a paranoid full re-hash.
