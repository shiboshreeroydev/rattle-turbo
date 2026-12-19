# Changelog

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
