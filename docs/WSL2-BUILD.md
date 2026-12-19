# Rattle Turbo — WSL2-te Compiler Build Guide (Devil-er PC)

> Goal: Anthropic Rattle compiler **nijei nijeke build** (self-hosting) kore
> `build/rattle` binary paowa, tarpor benchmark-e Rattle-er real number.
> Upstream hisab: **4–6 hours, 12 cores, 32 GiB RAM**, x86-64 Linux only.
> Tai Windows-e direct hobe na — WSL2 Ubuntu lagbe.

---

## Step 0 — Age hardware check (5 minute, sobcheye important)

Windows-e Task Manager → Performance:
- **RAM:** 32 GB thakle full bootstrap realistic. 16 GB hole chesta kora jay,
  kintu onek slow / OOM risk. 16 GB-er kom hole **build shuru koiro na** —
  cloud machine better.
- **CPU:** 12 core / 16 thread hole valo. 8 thread hole 6+ hours lagte pare.
- **Disk:** SSD-te **100 GB+ free** rakho (build ~10 GB, tests 100 GB porjonto).
- **CPU AVX2** support lagbe (last 10 bochorer pray sob CPU-te ache).

RAM/CPU kom hole amake bolo — cloud plan baniye dibo, ghonta noshto hobe na.

## Step 1 — WSL2 + Ubuntu install (PowerShell, Admin)

```powershell
wsl --install -d Ubuntu-24.04
wsl --set-default-version 2
```

Restart chaile restart, tarpor Ubuntu khule username/password set koro.

## Step 2 — WSL2-ke beshi RAM/CPU daw

Windows-e `C:\Users\<tomar-name>\.wslconfig` file baniye lekho
(32 GB RAM PC hole memory=24GB, 16 GB hole memory=12GB):

```ini
[wsl2]
memory=24GB
processors=12
swap=16GB
```

Tarpor PowerShell-e: `wsl --shutdown`, abar Ubuntu kholo.
Check: `free -h` ar `nproc` — RAM/core thikmoto dekhacche kina.

## Step 3 — Ubuntu-te toolchain install

```bash
sudo apt update
sudo apt install -y build-essential git curl python3 unzip zip tmux
# Bazelisk as bazel
mkdir -p ~/bin
curl -L -o ~/bin/bazel https://github.com/bazelbuild/bazelisk/releases/latest/download/bazelisk-linux-amd64
chmod +x ~/bin/bazel
echo 'export PATH="$HOME/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
bazel --version
# Rust (rustup) — AnTT build-er jonno
curl https://sh.rustup.rs -sSf | sh -s -- -y
source ~/.cargo/env
rustup target add x86_64-unknown-linux-musl
gcc --version; python3 --version; bash --version | head -1
```

## Step 4 — Rattle Turbo clone + upstream fetch

**Important:** kaj koro Ubuntu-r home-e (`~/`), `C:` drive-e (`/mnt/c/...`) na —
`/mnt/c` onek slow, build aro ghonta barbe.

```bash
cd ~
git clone https://github.com/shiboshreeroydev/rattle-turbo.git
cd rattle-turbo
python3 bootstrap.py --dry-run     # age dekho ki ki command cholbe
python3 bootstrap.py               # pinned upstream (100% same) + overlay
```

Eta `rattle-full/` folder-e upstream-er exact pinned commit
(`3237c1496...`) namabe. Download boro (959 MB tree), time lagbe.

## Step 5 — Preflight check (build shurur age)

```bash
cd ~/rattle-turbo
python3 production/bootstrap_compiler.py --check-only
```

- Sob **PASS** hole Step 6.
- **FAIL** thakle prottektar niche exact fix command deya ache — fix kore abar check.
- RAM FAIL hole `--force` diye jor koiro na; age Step 0/2 thik koro.

## Step 6 — Self-hosting compiler build (4–6 hours)

`tmux` use koro, jate terminal bondho holeo build cholte thake:

```bash
tmux new -s rattle-build
cd ~/rattle-turbo
python3 production/bootstrap_compiler.py --tree rattle-full 2>&1 | tee build.log
```

Stage-gulo: Cargo → AnTT build → AnTT diye first compiler →
**compiler nijei nijeke 4 bar rebuild** → last 2 O3 build byte-identical check.
Majhe **1 hour porjonto silent** thakte pare — eta normal, upstream-o boleche.
PC ghumate dio na (Windows sleep off), charger lagiye rakho.

Onno terminal theke progress: `tail -f ~/rattle-turbo/build.log`
tmux theke ber hote: `Ctrl+B`, tarpor `D`. Fire aste: `tmux attach -t rattle-build`

## Step 7 — Build shesh hole verify + smoke test

```bash
ls -lh ~/rattle-turbo/rattle-full/rattle/build/rattle
cd ~/rattle-turbo/rattle-full/rattle
echo hello | bazel run //tests/programs/cat
```

`hello` output ashle compiler diye program prove + run kaj koreche ✅

## Step 8 — Rattle-er real speed number (benchmark)

```bash
cd ~/rattle-turbo
python3 bench/compare_languages.py --runs 5 --rattle-tree rattle-full
```

Ebar C / Python / Rust / Go / **Rattle** — sobar measured number ashbe.
Result-ta amake pathao, README + release-e update kore dibo.

## Step 9 — Release package banano

```bash
cd ~/rattle-turbo
python3 production/package_release.py --help
```

Checksum + SBOM shoho tar.gz package hobe, GitHub release-e tulte parba.

---

## Problem hole

| Problem | Ki korba |
|---|---|
| RAM FAIL / OOM-killed | `.wslconfig`-e memory/swap barao, `--jobs` komao: `python3 production/bootstrap_compiler.py --jobs 4` |
| Build onek slow | `/mnt/c`-te kaj korcho kina check koro; `~/`-e thakte hobe |
| Bazel download fail | Internet check, `bazel --version` abar chalao |
| Majhpothe bondho hoye geche | Abar same command chalao — stage state/log theke resume bujhbe; `build.log` amake pathao |
| 1 hour silent | Normal. `tail -f build.log` + Task Manager-e CPU usage dekho |

## Sotti kotha

- Final `build/rattle` binary **verified na** (AnTT+musl link kore) — upstream-er
  nijer kotha. Proof recheck alada kore AnTT diye kora jay.
- Rattle research preview, security audited na — trusted/internal code-e use koro,
  untrusted code verify korte use koiro na.
- `--unproved` build fast, kintu kono guarantee nai — production-e kokhono na.
