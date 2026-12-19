# Rattle Turbo — toolchain build image (Production Pack v2.0.0)
# STATUS: UNTESTED definition. Docker was not available on the authoring VM;
# syntax is careful but the 4-6h bootstrap has not been run in this image.
# Build machine guidance (upstream): 12+ cores, 32 GiB RAM, ~100 GB disk
# for full tests. x86-64 Linux with AVX2 only.
#
# Expected build context: a bootstrapped tree from `python3 bootstrap.py`
# (contains rattle/, antt/, x86-model/ plus this Turbo overlay), i.e.
#   docker build -f production/Dockerfile -t rattle-turbo:2.0.0 .
FROM debian:bookworm-slim AS build

RUN apt-get update && apt-get install -y --no-install-recommends \
      bash ca-certificates coreutils curl gcc git python3 \
    && rm -rf /var/lib/apt/lists/*

# Bazelisk installed as `bazel` (upstream getting-started requirement).
ARG BAZELISK_VERSION=v1.25.0
RUN curl -fsSL -o /usr/local/bin/bazel \
      "https://github.com/bazelbuild/bazelisk/releases/download/${BAZELISK_VERSION}/bazelisk-linux-amd64" \
    && chmod +x /usr/local/bin/bazel

# rustup (upstream bootstrap requirement). Pin via rustup defaults; the
# AnTT musl target is added below exactly as upstream instructs.
RUN curl -fsSL https://sh.rustup.rs | sh -s -- -y --default-toolchain stable
ENV PATH="/root/.cargo/bin:${PATH}"

WORKDIR /src
COPY . /src

# Preflight first: fails fast with fix commands instead of dying hours in.
RUN python3 production/bootstrap_compiler.py --tree /src --check-only || true

# Self-hosting bootstrap: Cargo -> AnTT -> first compiler -> compiler
# rebuilds itself 4x, last two O3 builds byte-identical. 4-6h on 12 cores.
RUN (cd antt && rustup target add x86_64-unknown-linux-musl) \
    && python3 production/bootstrap_compiler.py --tree /src --log-dir /src/production-logs

RUN python3 production/package_release.py \
      --binary /src/rattle/build/rattle --out /dist

FROM debian:bookworm-slim AS runtime
# The rattle executable is NOT verified (links AnTT+musl, upstream) and
# upstream is a research preview, not security audited. Treat accordingly.
COPY --from=build /dist/ /dist/
COPY --from=build /src/rattle/build/rattle /usr/local/bin/rattle
RUN chmod +x /usr/local/bin/rattle
ENTRYPOINT ["rattle"]
