# turbo-hello — first Rattle program (UNCOMPILED)

Status: **not compiled, not proved, not run.** No Rattle compiler existed
on the authoring VM (bootstrap needs 4–6 hours on 12 cores / 32 GiB,
upstream). Syntax mirrors upstream `tests/programs/hello` (Rust dialect;
dialect programs use unproved std modules and get no verdict).

After bootstrapping the compiler
(`python3 production/bootstrap_compiler.py --tree ./rattle-full` on a
suitable x86-64 Linux machine), copy this folder into the upstream tree
and prove+run it the upstream way:

```sh
cp -r examples/turbo-hello rattle-full/rattle/tests/programs/
cd rattle-full/rattle
bazel test //tests/programs/turbo-hello:turbo-hello
echo hello | bazel run //tests/programs/cat   # upstream proved example
```

Expected output: `hello from rattle-turbo` (see `output`).

For a *proved* program with contracts, read upstream
`skills/rattle/SKILL.md` and `rattle/docs/GUIDE.md` first — contracts and
proofs are written in AnTT, and `bazel build` exiting 0 is the verdict.
