# Changelog

## Rattle Turbo — Advanced Edition v3.0.0 (2026-12-19)

Insight + developer-experience layer grounded in upstream docs
(GUIDE "What is missing", THREAT_MODEL, AnTT tooling/parallelism/
slow-checks, rattle skill). Verified core still 100% untouched;
production verdict unchanged.

### Added
- `contracts` subcommand: .rt proof-contract coverage scan (heuristic).
  Real upstream @3237c1496: 7,634 files, 80,083 functions, 34,916 with
  contracts (43.6%), requires 26,994 / ensures 44,633 / #[total] 1,399 /
  unsafe 3,629; examples 81.8%, compiler 46.1%, library 48.7%, tests 9.9%.
- `catalog`: 5 upstream examples + 58 test programs with sizes.
- `deps`: best-effort Bazel graph of upstream rattle/ — 2,045 BUILD
  files, 2,817 targets, 485 labels, 7,342 refs; //library/std 1,709x.
  Optional Graphviz DOT export.
- `report`: single-file HTML dashboard. `watch`: polling change
  detector -> incremental plan (--once for CI).
- `docs/WSL2-BUILD.md`, `README.bn.md` (Bangla), `SECURITY.md`,
  `CONTRIBUTING.md`, issue/PR templates, `.vscode/` settings/tasks/
  snippets, `.editorconfig`, `.pre-commit-config.yaml`.
- `production/healthcheck.py`: post-build verification, honest SKIPPED
  verdict without a compiler binary.
- Version bumped to 3.0.0; CI smoke-steps for new subcommands.
- Tests 36/36 (28 turbo + 8 production).

## Rattle Turbo — Advanced Edition v2.0.0 Production Pack (2026-12-19)

Production-level packaging around the self-hosting compiler, honest
readiness scorecard, and a measured cross-language benchmark. Verified
core still 100% untouched upstream; no bootstrap was run on the authoring
VM (4 cores / 7.8 GiB, no bazel/rustc — upstream needs 12 cores / 32 GiB).

### Added
- `production/bootstrap_compiler.py` — self-hosting bootstrap driver
  wrapping upstream `./bootstrap.sh`: preflight (x86-64 Linux/AVX2, cores,
  RAM, disk, gcc, bazel, rustup, cargo, bash≥4.4, x86-model, tree) with
  PASS/WARN/FAIL + fix commands, RAM-aware jobs `min(cores, RAM_GiB/4)`,
  stage plan/logs/resume state, `--check-only`/`--dry-run`/`--rebuild`/
  `--force`. Refuses on FAIL preflight by default.
- `production/turbo.bazelrc` — `user.bazelrc` template (disk/repository
  cache, jobs, timeouts) with cache-trust security warning; no
  proof-weakening flags.
- `production/Dockerfile` + `docker-compose.yml` — UNTESTED multi-stage
  toolchain build definition, 12 CPU / 32 GiB guidance.
- `production/package_release.py` — dist tar.gz + `SHA256SUMS` +
  SBOM-lite JSON (pinned commit, hashes, compiler_verified=false) +
  `install.sh`; `--dry-run` dummy packaging for tests.
- `bench/compare_languages.py` + `bench/workloads/` (Python/C/Rust/Go/
  Rattle, identical fib(32)+sort-200k checksum) +
  `bench/results-2026-12-19.json`.
- `docs/PRODUCTION.md` — readiness scorecard, deployment checklist,
  scaling/WSL2 guidance, measured speed table, attributed upstream claims.
- `examples/turbo-hello/` — UNCOMPILED example mirroring upstream hello,
  with exact bazel prove+run command.
- `production/test_production.py`; `tools/turbo` version bumped to 2.0.0.

### Measured (4-CPU Linux VM, median of 5, identical output verified)
- C gcc -O3 0.0494 s run (compile 0.1713 s) — fastest measured;
  C clang -O3 0.0533 s; Python 3.12.3 0.5303 s (~10.7× slower than gcc).
- Rust/Go/Rattle SKIPPED with reasons (no toolchain / no built compiler).
  "Faster than any language" is explicitly NOT claimed for Rattle yet.

## Rattle Turbo — Advanced Edition v1.0.0 (2026-12-19)

Advanced Edition by Shiboshree Roy, based on anthropics/rattle at pinned
commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` (Apache-2.0). Standalone
repository, not a GitHub fork. The verified compiler, AnTT proof assistant
and formal x86 model are 100% unchanged upstream code; everything below is
an added performance/developer layer around them.

### Added
- `bootstrap.py` / `bootstrap.sh` / `bootstrap-windows.bat` — one-command
  fetch of the exact pinned upstream (blobless partial clone, sparse
  profiles `full|rattle|antt|x86|skills`, `--jobs`, `--dry-run`), HEAD
  verification against the pin, overlay application, and `doctor` run.
- `upstream.lock.json` — pinned repo/commit/license/date.
- `tools/turbo/rattle_turbo.py` — zero-dependency Python 3.10+ CLI:
  `doctor`, `plan` (git-diff incremental planner with narrow Bazel
  targets; docs-only = no compiler build), `fingerprint` (parallel
  blake2b + persistent cache), `check` (parallel checks), `bench` /
  `bench-compare` (stats + regression verdict), `audit` (areas, largest
  files, TODO counts, secret scan file+line only), `version`.
  All commands support `--json` where applicable; Windows + Linux.
- `tools/turbo/test_rattle_turbo.py` — unit test suite.
- `.github/workflows/turbo-ci.yml` — fast CI on Python 3.10/3.12.
- `run-turbo-windows.bat`, `Makefile.turbo`, root `.gitignore` (Turbo
  artefacts only), original `assets/rattle-turbo-logo.svg`.
- `docs/ADVANCED.md` — design, measured benchmarks, honest limits.
- README: Advanced Edition header with the full original upstream README
  preserved below it; exact upstream `LICENSE` and `NOTICE` included.

### Measured (4-CPU Linux VM, Python 3.12.3)
- Real upstream tree (59,151 files / 959 MB; 57,836 files / 652.8 MB
  hashed): fingerprint cold serial 62.65 s → parallel 24.14 s (2.6×);
  warm cache 0.39 s (~160× vs cold serial). Identical tree digest.
- Parallel `check` 1.97 s → 0.68 s (2.9×) for 6 checks on 4 jobs.

## Upstream note

anthropics/rattle is a single-commit research preview at the pinned
commit above: "Not maintained and not accepting contributions", not
security audited. See the original README preserved in `README.md`.
