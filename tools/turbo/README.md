# Rattle Turbo CLI (`rattle-turbo`)

Zero-dependency Python 3.10+ companion for the Rattle repository.
It never modifies the verified compiler, AnTT, or the x86 model — it makes
the workflow around them faster. Windows + Linux (the Rattle compiler
itself is x86-64 Linux only; use WSL2 on Windows for that part).

## Usage

```sh
python3 tools/turbo/rattle_turbo.py doctor            # machine/toolchain ready?
python3 tools/turbo/rattle_turbo.py plan              # minimal build/test for your diff
python3 tools/turbo/rattle_turbo.py plan --files README.md
python3 tools/turbo/rattle_turbo.py fingerprint       # parallel hash + cache
python3 tools/turbo/rattle_turbo.py check --cmd "lint=python3 -m py_compile x.py"
python3 tools/turbo/rattle_turbo.py bench --runs 5 --out bench.json -- <command>
python3 tools/turbo/rattle_turbo.py bench-compare old.json bench.json
python3 tools/turbo/rattle_turbo.py audit
python3 tools/turbo/rattle_turbo.py contracts --root rattle-full
python3 tools/turbo/rattle_turbo.py catalog --root rattle-full
python3 tools/turbo/rattle_turbo.py deps --root rattle-full/rattle --dot deps.dot
python3 tools/turbo/rattle_turbo.py report
python3 tools/turbo/rattle_turbo.py watch --once
python3 tools/turbo/rattle_turbo.py --help
```

Every command accepts `--root <dir>` (default: auto-detect repo root) and
`--json` for machine-readable output, except `bench-compare` which takes
two report files. `fingerprint` writes `.rattle-turbo-cache.json` in the
repo root (gitignored); `--no-cache` forces a full re-hash, `--jobs 1`
forces serial.

## Tests

```sh
python3 -m unittest discover -s tools/turbo -v
```

See [`docs/ADVANCED.md`](../../docs/ADVANCED.md) for design, measured
benchmarks, and honest limits.
