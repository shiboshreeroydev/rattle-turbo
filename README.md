<p align="center">
  <img src="assets/rattle-turbo-logo.svg" alt="Rattle Turbo logo" width="160">
</p>

# Rattle Turbo — Advanced Edition ⚡

**By Shiboshree Roy (Devil)** · Advanced Edition based on
[anthropics/rattle](https://github.com/anthropics/rattle) (Apache-2.0) ·
Original credit, `LICENSE` and `NOTICE` preserved · **Standalone repository,
not a GitHub fork** · [বাংলা README](README.bn.md)

> [!WARNING]
> Upstream Rattle is a **research preview, not security audited**, and not
> maintained / not accepting contributions. Do not use it for deployment or
> verification of untrusted or malicious code. That warning applies in full
> to this Advanced Edition — see the original README below.

## v3.0.0 — Contracts, Catalog, Deps, Dashboard 🧭

Grounded in a plain read of upstream's own docs
(`rattle/docs/GUIDE.md` "What is missing", `rattle/docs/THREAT_MODEL.md`,
`antt/docs/tooling.md`, `antt/docs/parallelism.md`,
`antt/docs/slow-checks.md`, `skills/rattle/SKILL.md`) — new insight
tooling around the untouched verified core:

- `contracts` — proof-contract coverage scan of `.rt` files. Measured
  2026-12-19 on the real upstream tree at pinned commit `3237c1496`
  (plain-text heuristic, not a proof check): **7,634 .rt files, 80,083
  functions, 34,916 with contracts (43.6% coverage)**;
  requires=26,994, ensures=44,633, `#[total]`=1,399, unsafe=3,629.
  By area: `rattle/examples` 81.8% coverage, `rattle/compiler` 46.1%
  (57,732 fn), `rattle/library` 48.7% (unsafe=2,765 — the library is
  where unsafe concentrates), `rattle/tests` 9.9%. Largest file by
  contracts: `rattle/library/std/src/os/linux.rt` (1,168).
- `catalog` — upstream catalogue: **5 examples** (`chunks`, `exprc`,
  `ray_tracer` 4.1 MB, `rounding`, `zlib`) + **58 test programs**
  under `rattle/tests/programs/` (cat, hello, vec, mutex, dekker, ...),
  with file counts/sizes.
- `deps` — best-effort Bazel graph of upstream `rattle/` (regex parse,
  not `bazel query`): **2,045 BUILD files, 2,817 targets, 485 distinct
  dep labels, 7,342 references**; most depended upon
  `//library/std` (1,709×), then `//compiler/base` (277×),
  `//compiler/lemmas/goals:goal_lemmas` (262×). `--dot` exports Graphviz.
- `report` — single-file HTML dashboard (doctor/audit/cache/bench/
  contracts, inline CSS, no external assets); `watch` — polling change
  detector that prints the incremental `plan` (`--once` for CI).
- Developer experience: `.vscode/` settings/tasks/contract snippets
  (syntax from `skills/rattle/SKILL.md`; upstream AnTT grammar lives at
  `antt/editors/antt.tmLanguage.json`), `.editorconfig`,
  `.pre-commit-config.yaml` (local hooks: tests + audit).
- Governance: `SECURITY.md`, `CONTRIBUTING.md`, issue/PR templates,
  Bangla [`README.bn.md`](README.bn.md), WSL2 compiler-build guide in
  [`docs/WSL2-BUILD.md`](docs/WSL2-BUILD.md), and
  `production/healthcheck.py` (post-build verification; SKIPPED honestly
  when no `build/rattle` exists).
- Tests: **36/36** (28 turbo + 8 production). Production verdict
  unchanged: trusted/internal ✅, general production/untrusted ❌.

## v2.0.0 Production Pack 🏭

Production-level packaging around the self-hosting compiler — with an
honest readiness verdict, not marketing. Full scorecard:
[`docs/PRODUCTION.md`](docs/PRODUCTION.md).

- `production/bootstrap_compiler.py` — one-command driver for upstream's
  self-hosting bootstrap (Cargo → AnTT → first compiler → compiler
  rebuilds itself 4×, last two O3 builds byte-identical): preflight with
  fix commands, RAM-aware jobs, stage logs/resume, `--dry-run`.
  Needs 12+ cores / 32 GiB / x86-64 Linux (WSL2 on Windows); 4–6 hours.
- `production/turbo.bazelrc`, `Dockerfile` + `docker-compose.yml`
  (UNTESTED definitions), `package_release.py` (tar.gz + SHA256SUMS +
  SBOM-lite + install.sh).
- `bench/compare_languages.py` — same workload, measured: on a 4-CPU VM
  C/gcc -O3 **0.0494 s** 🏆, C/clang 0.0533 s, Python 0.5303 s;
  Rust/Go/Rattle SKIPPED (no toolchain/compiler here). **"Faster than any
  language" is not claimed for Rattle until this harness measures it** on
  a bootstrap machine.
- Production verdict: research/internal use on trusted code ✅;
  untrusted code / general production deployment ❌ (not security
  audited, known holes, final executable unverified, x86-64 Linux only,
  incomplete stdlib — upstream's own limits).

## What is this?

Anthropic's Rattle is a verified Rust-like language + the AnTT proof
assistant + a formal x86 processor model. Its compiler takes **4–6 hours to
bootstrap** and its proofs are the whole point — so Rattle Turbo does **not**
touch the verified compiler, AnTT, or the x86 model. Changing verified core
would break proofs, and claiming "the verified compiler is now faster"
without re-proving it would be fake.

Instead, Rattle Turbo is a **real, tested performance/developer layer around
that core** that makes the everyday workflow measurably faster and more
advanced than working with the raw upstream tree:

| Turbo feature | Why it's faster / more advanced |
|---|---|
| `bootstrap.py` | One command fetches the **exact pinned upstream commit** (`3237c149…`, verified after fetch) with a blobless partial clone + optional sparse profiles (`rattle` / `antt` / `x86` / `skills`), then applies this overlay. 100% same upstream code, without vendoring a stale copy of upstream's **59,151 files / 959 MB** working tree. |
| `plan` | Git-diff incremental planner: changed files → minimal build/test commands per area. **Docs-only change = no compiler build at all.** A `library/std` change → `bazel test //library/std/...`, not the ~90+45 min full suite. |
| `fingerprint` | Parallel blake2b hashing of the whole tree with a persistent cache. Measured below: warm run **~28× faster** than cold. |
| `check` | Many shell checks in parallel with per-check timing. Measured below: **2.9× faster** than serial on 4 cores. |
| `doctor` | Machine/toolchain readiness (OS/CPU/RAM/disk, bazel/rustc/cargo/clang/gcc, `rattle/build/rattle`) with fix hints — *before* you burn hours on a build that was never going to work. |
| `bench` + `bench-compare` | Time any command N times (min/median/mean/p95/max), save JSON, compare two reports with a regression verdict. |
| `audit` | Repo health: files/bytes by area, largest files, TODO/FIXME/HACK counts, possible-secret scan (file+line only, never the value). |
| Fast CI | `.github/workflows/turbo-ci.yml` proves the Turbo layer on Python 3.10 + 3.12 in about a minute — it deliberately does not bootstrap the compiler. |
| Windows runner | `run-turbo-windows.bat` + `bootstrap-windows.bat`. Turbo runs natively on Windows; the Rattle compiler itself is x86-64 Linux only (use WSL2 for that part). |

Zero dependencies: Python 3.10+ standard library only, Windows + Linux.

### Measured numbers (real, reproducible)

Measured 2026-12-19 on a 4-CPU Linux VM (Python 3.12.3), fingerprinting
the **real upstream tree** (59,151 files / 959 MB total; Turbo hashes
57,836 files / 652.8 MB after skipping `.git`, symlinks and build dirs);
full method in [`docs/ADVANCED.md`](docs/ADVANCED.md):

| Operation | Time |
|---|---:|
| Fingerprint upstream, cold, serial (`--jobs 1`) | 62.65 s |
| Fingerprint upstream, cold, parallel (`--jobs 4`) | 24.14 s (**2.6×**) |
| Fingerprint upstream, warm cache (57,836/57,836 hits) | 0.39 s (**~160× vs cold serial**) |
| `check`: 6 checks serial → parallel (4 jobs) | 1.97 s → 0.68 s (**2.9×**) |

These are workflow speedups around the verified core — honestly labelled,
not a claim that the verified compiler itself compiles faster.

## Quick start

```sh
# 1. Get 100% same upstream (pinned commit, verified) + this overlay:
python3 bootstrap.py --dry-run          # see every command first
python3 bootstrap.py                    # full tree into ./rattle-full
python3 bootstrap.py --profile rattle   # or sparse: rattle/ + skills/ only

# 2. Inside the full tree (or right here, for the Turbo layer alone):
python3 tools/turbo/rattle_turbo.py doctor
python3 tools/turbo/rattle_turbo.py plan
python3 tools/turbo/rattle_turbo.py fingerprint
python3 tools/turbo/rattle_turbo.py check
python3 tools/turbo/rattle_turbo.py audit
python3 tools/turbo/rattle_turbo.py contracts --root rattle-full
python3 tools/turbo/rattle_turbo.py catalog --root rattle-full
python3 tools/turbo/rattle_turbo.py deps --root rattle-full/rattle --dot deps.dot
python3 tools/turbo/rattle_turbo.py report
python3 tools/turbo/rattle_turbo.py watch --once
python3 -m unittest discover -s tools/turbo -v
```

Windows: double-click `run-turbo-windows.bat`, or `bootstrap-windows.bat`
for the full upstream tree.

## Honest limits

- The verified compiler / AnTT / x86 model are **100% unchanged upstream
  code** at the pinned commit in [`upstream.lock.json`](upstream.lock.json).
  Turbo speeds up the workflow around them; it does not re-prove or
  accelerate the verified core itself.
- This repo does not vendor all of upstream (**59,151 files, 959 MB** working tree at the pinned commit);
  `bootstrap.py` fetches it exactly, which also means it can never go stale
  against the pin. Original `LICENSE`/`NOTICE` are included here for
  attribution, and the full original README is preserved below.
- Building the Rattle compiler still needs x86-64 Linux, ~16 GiB RAM to use
  (32 GiB to bootstrap), Bazelisk as `bazel`, rustup, gcc — run `doctor`
  first. See [`docs/ADVANCED.md`](docs/ADVANCED.md) and
  [`tools/turbo/README.md`](tools/turbo/README.md).

---

# Original upstream README (anthropics/rattle, unchanged below)

# Rattle

Research preview. Not maintained and not accepting contributions.

> [!WARNING]
> Rattle is not security audited, so it should not be used for deployment or verification of untrusted or malicious code.

Rattle is a Rust-like, dependently-typed language with the following goals:

- **Correctness**: Rattle enables end-to-end verification of general-purpose programs, all the way down to their executable's bytes running on the target processor. It includes memory safety by default but scales up to functional correctness proofs of large systems, and it clearly states its assumptions on its environment.
- **Fast compilation**: Rattle aims for 10x faster debug builds than Rust and fast incremental builds, with less than 100ms from an edit to a binary in incremental mode.
- **Fast binaries**: Rattle is as expressive as Rust and is suitable for low-level systems programming, from OS kernels and drivers to language runtimes to distributed systems. It has a fully verified, self-hosted O3 backend that is competitive with LLVM O3.

We built Rattle to enable the development of high-performance, general-purpose programs with strong correctness guarantees and a relatively small trusted codebase. Our design of Rattle is intended to scale to large codebases and with increasing model intelligence, where smarter models can assist with mechanizing the proofs for increasingly complex implementations. We believe formal verification of programs is a critical technology for enabling the correct and secure development of software when LLMs write most code.

This repository contains several major artifacts:

| Folder | Contents |
|---|---|
| [`rattle/`](rattle/README.md) | The Rattle language: its compiler, program logic, standard library and examples |
| [`antt/`](antt/README.md) | AnTT, the dependent type theory and proof assistant in which contracts and proofs are written |
| [`x86-model/`](x86-model/README.md) | A formal model of x86 processors and Linux processes, in both Lean and AnTT |

## Overview

Rattle functions are annotated with `requires` and `ensures` contracts, which are expressed in AnTT. For example, this accessor of [a `Vec`](rattle/tests/programs/vec/vec/src/lib.rt) has no bounds check, since each caller proves that the index is in bounds.

```rattle
#[total]
pub fn at(&self, index: usize) -> &T
    requires { index < length self.now }
    ensures { specs.IsAt self.now index result.now }
{
    unsafe { &*self.buffer.as_ptr().add(index) }
}
```

Rattle has fully defined formal semantics on its MIR, the compiler's intermediate representation, and a function's contracts are lifted into proof obligations over its MIR. The compiler then lowers MIR into an x86 Linux executable via its verified backends, and each backend has to prove that it preserves the original program's semantics. Because the surface language does not currently have defined semantics, the frontend's compilation of Rattle source to MIR is trusted. 

The compiler itself is [bootstrapped directly from AnTT](rattle/README.md#bootstrapping). See [the threat model](rattle/docs/THREAT_MODEL.md) for more details.

## Demos

### Rattle

- [A verified compiler](rattle/examples/exprc/README.md) from a small expression language to x86 executables. Its specification is just an interpreter, and its theorem is one line: when Linux loads and runs the bytes it emits, they print what the interpreter returns.
- [A verified zlib](rattle/examples/zlib/README.md) that decompresses whole files about 1.5x as fast as libdeflate, the fastest unverified library in our preliminary benchmark. Three implementations meet the same 500-line specification, and even the inline AVX-512 assembly is proved.
- [A verified ray tracer](rattle/examples/ray_tracer/README.md), proved from the physics over real numbers down to floating point, SIMD and threads. Its specification is proven to converge to the rendering equation, and the implementation is competitive with industry ray tracers on millions of shapes (preliminary).

### AnTT

- [Nearly all of Lean's Mathlib](antt/mathlib/README.md), as an AnTT library: over 230,000 theorems, translated and checked.
- [An existing Lean proof of the Generalized Riemann Hypothesis](antt/mathlib/README.md), based on Levent Alpöge's proof with Claude, and translated into 1.4 GB of AnTT proof terms and checked. The same checker that verifies your Rattle programs scales to research mathematics. Note that this proof has not been peer-reviewed yet.

### The formal x86 processor model

- [Linux boots on the model](x86-model/x86-examples/README.md), from reset to a shell on four processors. It can also boot a second Linux inside a virtual machine. The model is executable (in Lean) and complete enough to run a real kernel.
- [Full user-space applications](x86-model/x86-examples/README.md), such as GCC, Python, Java with its JIT, nginx and Doom run. Even Lean runs on the model, where it checks a proof about the model while running on the model.
- [A verified compiler for a small expression language in Lean](x86-model/x86-demo/README.md), the counterpart of the Rattle one, shows how to prove programs against the model.

## Getting Started

- To write Rattle programs, [build the compiler](rattle/README.md#building-from-source) and read [the guide](rattle/docs/GUIDE.md).
- To learn AnTT, read [the primer](antt/docs/primer.md).
- To work with an AI model, give it [the two skills](skills). They follow the Agent Skills format, so you can copy them into your tool's folder of skills.
- To run binaries on the x86 processor model, follow [its build instructions](x86-model/README.md#building) and look at [the demo applications](x86-model/x86-examples/README.md).

## Security considerations

[The threat model](rattle/docs/THREAT_MODEL.md) enumerates the trusted base, and lists known holes. [AnTT's README](antt/README.md#trusted-base) describes the proof checker's trusted base.

- AnTT and Rattle both have known holes, and there may be more. Please do not use either for production use cases.
- Bootstrapping the Rattle toolchain depends on AnTT, which is currently unverified, which then uses the Rust toolchain. Theorems about Rattle's compiler do not strictly carry over to the `rattle` executable since it statically links AnTT and musl.
- Our proofs end at a model of x86 and Linux, whose match with the real ones is tested, not proved. It makes assumptions about its environment, and nothing checks them at run time. For example, it assumes the processor and kernel have no bugs, no debugger is attached, and nobody (including the program itself) writes to its memory through `/proc`. See [the threat model summary](rattle/docs/THREAT_MODEL.md#the-machine) and the full lists of assumptions for [Linux](x86-model/x86-user/docs/CLAIM.md) and [the processor](x86-model/x86/docs/CLAIM.md).
- A check does not defend against hostile build files or forged caches. Do not share AnTT's or Bazel's cache with people or jobs that you do not trust.
- Rattle makes no guarantees for a program that's built without proofs.
- The scripts under `tools` and `tests` folders are for trusted input only.

## Open questions

- **Effects**: Contracts can say which system calls a function makes and whether it may panic or fail to terminate, but each statement has its own mechanism. Can we unify these with an effect system in the surface language?
- **Contract legibility**: How can we make contracts legible to human readers that aren't familiar with AnTT? And how can we design the "pit of success" for adopting formal methods?
- **Proving abort-freedom with stack and heap overflows**: Rattle's semantics model stack and heap overflows but currently don't provide a mechanism to rule them out. How should resource bounds look in contracts and get passed to the optimizing backend?
- **Proving liveness and constant time**: We can prove termination but can't show liveness or security properties around timing or side channels.
- **Proving FFI**: Calls to C take their declared contract as an axiom, and no theorem covers the resulting executable. Is there a way we can easily compose theorems across languages?
- **Rattle for kernel development**: Rattle is ideal for high assurance kernel development but needs a freestanding target, model of the hardware, and assembly stubs that don't conform to the calling convention.
- **More targets**: How should library crates be proven across multiple target architectures and operating systems? We currently only support x86-64 Linux with no glibc.
- **Scaling verification**: Rattle currently verifies a single userspace Linux process. How can it scale up to theorems for large distributed systems?
- **Incremental adoption**: How can we make it easy to incrementally adopt Rattle within an existing Rust crate graph as well as from other language ecosystems, like JavaScript, the JVM, and .NET?
- **Toolchain and package management**: Rattle currently assumes a monorepo-like setup driven by Bazel and doesn't provide any package registry.

## Acknowledgments

Rattle builds on decades of work from the programming languages community. We owe the most to:

- **Rust**: Rattle's syntax, type system, MIR, and standard library all follow Rust's, and our borrow checker follows Polonius. Our design for pinning comes from withoutboats's articles, especially Pinned Places (withoutboats, 2024).
- **RustBelt and its successors**: Our program logic builds on Iris (Jung et al., JFP 2018), RustBelt (Jung et al., POPL 2018), RustBelt Meets Relaxed Memory (Dang et al., POPL 2020), RustHornBelt (Matsushita et al., PLDI 2022), RefinedRust (Gäher et al., PLDI 2024) and its follow-up (Gäher et al., OOPSLA 2026), and Nola (Matsushita et al., PLDI 2025).
- **Semantics**: MIR's semantics draw on MiniRust, Miri (Jung et al., POPL 2026), Interaction Trees (Xia et al., POPL 2020), Choice Trees (Chappe et al., POPL 2023), and VIP (Lepigre et al., POPL 2022).
- **Termination and deadlock freedom**: We follow Deadlock-Free Channels and Locks (Leino et al., ESOP 2010), Modular Termination Verification (Jacobs et al., ECOOP 2015), and Ghost Signals (Reinhard et al., CAV 2021).
- **Verified compilation**: Our backend's proofs follow the papers on CompCert (Leroy, CACM 2009) and Concurrent CompCert (Cuellar et al., Princeton TR 2020), along with Sequential Reasoning for Optimizing Compilers under Weak Memory Concurrency (Cho et al., PLDI 2022).
- **Compilers and runtimes**: We take our approach to generics from Swift, many optimizations from LLVM, our compiler's data-oriented design from Zig, and our allocator's design from Mimalloc (Leijen et al., APLAS 2019).
- **Type theory**: AnTT implements Cartesian cubical type theory (Angiuli et al., MSCS 2021) with higher inductive types (Cavallo et al., POPL 2019). It draws on cooltt, redtt, Agda, and András Kovács's cctt and smalltt, and its libraries follow Lean and Mathlib.
- **Processor and memory modeling**: We implement a standard non-deterministic operational semantics that describe x86 processors. The instruction semantics are based on the Intel and AMD manuals, as well as on synthesis of observed experimental data, similar to Stratified Synthesis (Heule et al., PLDI 2016). We implement an x86-TSO memory model (Sewell et al., CACM 2010).

See [Rattle's related work](rattle/RELATED_WORK.md), [AnTT's sources](antt/docs/sources.md), and [the notices](NOTICE) for the full lists.

## License

Copyright 2026 Anthropic PBC

The code is under the [Apache License 2.0](LICENSE), except where a folder's `NOTICE` or license file says otherwise. [`NOTICE`](NOTICE) lists the notices for the work of others.
