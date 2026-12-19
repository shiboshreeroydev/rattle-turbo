# Rattle Turbo — Advanced Edition ⚡ (বাংলা)

**Shiboshree Roy (Devil)**-এর বানানো advanced edition, ভিত্তি
[anthropics/rattle](https://github.com/anthropics/rattle) (Apache-2.0)।
Standalone repo, GitHub fork না। Original credit/LICENSE/NOTICE রাখা আছে।

## এটা কী?

Anthropic-এর Rattle হলো verified Rust-like language + AnTT proof
assistant + formal x86 model। Compiler bootstrap-এ 4–6 ঘণ্টা লাগে
(12 cores / 32 GiB RAM, x86-64 Linux only)। Rattle Turbo verified core-এ
হাত দেয় না — proof ভেঙে যাবে। Turbo হলো তার চারপাশের real, tested
performance/developer layer:

- `bootstrap.py` — এক command-এ exact pinned upstream commit (100% same
  code) + Turbo overlay; sparse profile-এ শুধু দরকারি অংশ, তাই fast।
- `plan` — incremental planner; docs-only change = compiler build-ই লাগে না।
- `fingerprint` — parallel hash + cache (real upstream: 62.65s → 24.14s
  parallel → 0.39s warm cache)।
- `contracts` / `catalog` / `deps` — upstream tree-র proof-contract
  coverage, examples/test-programs catalog, Bazel deps graph।
- `doctor` / `check` / `bench` / `audit` / `report` / `watch` — machine
  check, parallel checks, benchmark regression, repo health, HTML
  dashboard, change watcher।
- `production/` — self-hosting compiler build driver, packaging,
  healthcheck; WSL2 guide: [`docs/WSL2-BUILD.md`](docs/WSL2-BUILD.md)।

## Quick start

```sh
python3 bootstrap.py --dry-run
python3 bootstrap.py --profile rattle
python3 tools/turbo/rattle_turbo.py doctor
python3 tools/turbo/rattle_turbo.py contracts --root rattle-full
python3 -m unittest discover -s tools/turbo -v
```

Windows-এ Turbo native চলে; compiler-এর জন্য WSL2 লাগবে।

## সত্যি কথা (honest limits)

- Upstream research preview, **security audited না**, known holes আছে।
  Untrusted code verify/deploy করতে ব্যবহার করো না।
- Final `rattle` executable verified না (AnTT+musl link করে)।
- Production verdict: trusted/internal code ✅, general production ❌।
- "সব language থেকে faster" — measure না করে claim করা হয়নি।
  Measured: C/gcc -O3 fastest (0.0494s), Python 0.5303s; Rattle-এর
  number compiler build হলেই benchmark harness দেবে।

বিস্তারিত: [README.md](README.md) · [docs/ADVANCED.md](docs/ADVANCED.md) ·
[docs/PRODUCTION.md](docs/PRODUCTION.md)
