#!/usr/bin/env bash
# Rattle Turbo — cloud build machine setup (Ubuntu 24.04 x86-64)
# Installs: build tools, Bazelisk as `bazel`, rustup + musl target, tmux.
# Safe to re-run. Does NOT start the compiler build.
set -euo pipefail

echo "== Rattle Turbo cloud setup =="
uname -m
if [ "$(uname -m)" != "x86_64" ]; then
  echo "ERROR: Rattle needs x86-64 Linux (got $(uname -m))." >&2
  exit 1
fi
free -h | head -2
nproc

sudo apt-get update
sudo apt-get install -y build-essential git curl python3 unzip zip tmux htop

mkdir -p "$HOME/bin"
if [ ! -x "$HOME/bin/bazel" ]; then
  curl -L -o "$HOME/bin/bazel" \
    https://github.com/bazelbuild/bazelisk/releases/latest/download/bazelisk-linux-amd64
  chmod +x "$HOME/bin/bazel"
fi
export PATH="$HOME/bin:$PATH"
grep -qxF 'export PATH="$HOME/bin:$PATH"' "$HOME/.bashrc" || \
  echo 'export PATH="$HOME/bin:$PATH"' >> "$HOME/.bashrc"

if [ ! -x "$HOME/.cargo/bin/rustup" ]; then
  curl https://sh.rustup.rs -sSf | sh -s -- -y
fi
# shellcheck disable=SC1091
source "$HOME/.cargo/env"
rustup target add x86_64-unknown-linux-musl

echo "== Versions =="
gcc --version | head -1
bazel --version || true
rustc --version
python3 --version
bash --version | head -1
echo "Setup done. Next:"
echo "  python3 bootstrap.py"
echo "  python3 production/bootstrap_compiler.py --check-only"
