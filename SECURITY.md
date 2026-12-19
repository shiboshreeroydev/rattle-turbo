# Security Policy

## Honest status first

Rattle Turbo is an advanced-edition tooling layer around
[anthropics/rattle](https://github.com/anthropics/rattle). Upstream Rattle
is a **research preview, not security audited**, with known holes listed
in its threat model (`rattle/docs/THREAT_MODEL.md` upstream). That status
applies in full here:

- Do **not** use Rattle (or Turbo) to verify or deploy untrusted/malicious code.
- A verified program can still abort (stack/heap/thread exhaustion); the
  backend theorem allows stack overflow at any call.
- The final `rattle` executable is **not verified** (it links AnTT + musl);
  the front end (source -> MIR) and AnTT kernel/elaborator are trusted.
- `--unproved` builds make no guarantees; even safe code can corrupt memory.
- Never share Bazel/AnTT caches with people or jobs you do not trust
  (upstream warning; Turbo's cache config repeats it).

## Where to report

- **Verified core / compiler / AnTT / x86 model bugs:** these are upstream
  Anthropic code, untouched by Turbo. Report to
  [anthropics/rattle](https://github.com/anthropics/rattle) (note upstream
  says it is not maintained / not accepting contributions).
- **Rattle Turbo tooling bugs** (doctor/plan/fingerprint/contracts/deps/
  report/watch/bootstrap driver/packaging): open an issue in this repo.
  Never paste secrets, tokens, or private code into an issue; Turbo's
  `audit` reports secret patterns as file:line only, keep it that way.
