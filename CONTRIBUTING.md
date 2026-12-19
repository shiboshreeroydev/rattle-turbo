# Contributing to Rattle Turbo

Rattle Turbo is the advanced-edition **tooling layer** around Anthropic's
Rattle (Apache-2.0). The verified compiler, AnTT, and x86 model are
upstream code and stay untouched here — changes to them belong upstream.

## Ground rules

- Zero dependencies: Python 3.10+ standard library only for Turbo code.
- Honest claims only: measured numbers, labelled heuristics
  (`contracts`/`deps` are plain-text/regex scans, not proof checks or
  `bazel query`), and no "production safe" / "faster than any language"
  claims without a measurement in the repo.
- Never weaken a contract, add `proved = False`/`unproved`, or touch
  verified core to make something pass (upstream skill rule).
- Before writing Rattle (`.rt`) or AnTT (`.antt`) code, read the matching
  upstream skill (`skills/rattle/SKILL.md` / `skills/antt/SKILL.md`).

## Develop

```sh
python3 -m unittest discover -s tools/turbo -v
python3 -m unittest discover -s production -v
python3 tools/turbo/rattle_turbo.py doctor
python3 tools/turbo/rattle_turbo.py contracts --root rattle-full  # full tree
```

Optional: `pip install pre-commit && pre-commit install` runs the tests
+ audit on every commit (local hooks, see `.pre-commit-config.yaml`).

## Pull requests

Say what you measured, on what machine, and what is still untested
(e.g. Dockerfile, turbo-hello compile). Keep the honest-limits wording in
README/docs intact.
