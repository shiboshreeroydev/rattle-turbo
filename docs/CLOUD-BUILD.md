# Rattle Turbo — Cloud Build Plan (self-hosting compiler)

Goal: build the Rattle compiler with itself (`build/rattle`) on a rented
x86-64 Linux machine, run the cross-language benchmark with Rattle included,
download the results, delete the machine. Upstream figures: **4–6 hours on
12 cores with 32 GiB RAM**.

Prices checked 2026-12-19 (list prices, verify at checkout — they change):

| Option | Spec | ~6 h cost | Verdict |
|---|---|---:|---|
| **Hetzner CCX43 (Helsinki)** | 16 dedicated vCPU / 64 GB / 360 GB NVMe, €0.377/h | **~€2.3** | ⭐ Recommended: dedicated cores, hourly billing, delete when done |
| Hetzner CCX33 (Helsinki) | 8 dedicated vCPU / 32 GB, €0.189/h | ~€1.1–1.7 | Cheaper, build may take 8–9 h |
| AWS EC2 c7i.4xlarge on-demand (Mumbai) | 16 vCPU / 32 GiB, $0.714/h + EBS | ~$4.3 | Reliable backup plan |
| AWS Spot | same, ~$0.26/h | ~$1.6 | ❌ Can be reclaimed mid-build |
| GitHub Actions 16-core larger runner | 16 vCPU / 64 GB, $0.042/min | ~$15.1 | ❌ Needs Team/Enterprise org + payment; 6 h job limit is exactly the build length |
| Kaggle free notebook | 4 cores / 30 GB, 12 h session, 20 GB saved disk | $0 | ⚠️ Free try: 4 cores may exceed the 12 h session; no resume guarantee |

Budget with safety margin: **€5** on Hetzner covers build + benchmark +
a failed first attempt. Set a billing alert; delete the server the same day.

## Plan A — Hetzner CCX43 (recommended)

1. Create account at hetzner.com (card/PayPal; identity verification may be
   asked — use your real details). Enable 2FA.
2. Cloud Console → Create Server:
   - Location: **Helsinki (HEL1)** (cheapest CCX pricing)
   - Image: **Ubuntu 24.04**
   - Type: **CCX43** (16 dedicated vCPU / 64 GB)
   - SSH key: add your public key (or use the emailed root password once,
     then set up key login and disable password login)
   - Name: `rattle-build`
3. SSH in and run the setup script from this repo:

```sh
ssh root@<server-ip>
git clone https://github.com/shiboshreeroydev/rattle-turbo.git
cd rattle-turbo
bash production/cloud-setup.sh          # toolchain: gcc, bazelisk, rustup+musl, tmux
python3 bootstrap.py                    # pinned upstream + overlay into rattle-full/
python3 production/bootstrap_compiler.py --check-only   # expect PASS
tmux new -s rattle-build
python3 production/bootstrap_compiler.py --tree rattle-full 2>&1 | tee build.log
# detach: Ctrl+B then D   |   reattach: tmux attach -t rattle-build
```

4. Monitor from another SSH session: `tail -f ~/rattle-turbo/build.log`,
   `htop` (install if needed). One silent hour is normal (upstream).
5. Verify + benchmark:

```sh
ls -lh rattle-full/rattle/build/rattle
cd rattle-full/rattle && echo hello | bazel run //tests/programs/cat
cd ~/rattle-turbo
python3 bench/compare_languages.py --runs 5 --rattle-tree rattle-full
python3 production/healthcheck.py --help
```

6. Download results to your PC, then **delete the server** in the console
   (hourly billing stops only on delete, not on shutdown):

```sh
scp root@<server-ip>:~/rattle-turbo/build.log .
scp root@<server-ip>:~/rattle-turbo/rattle-full/rattle/build/rattle .
```

## Plan B — AWS on-demand (if Hetzner verification fails)

EC2 → Launch instance: Ubuntu 24.04, **c7i.4xlarge** (16 vCPU/32 GiB),
region ap-south-1 (Mumbai), 100 GB gp3 root volume, key pair login.
Same commands as Plan A from step 3. Terminate (not stop) when done.
On-demand only — Spot can be reclaimed during the 4–6 h bootstrap.

## Plan C — Kaggle free attempt ($0, risky)

CPU notebook: 4 cores / 30 GB RAM / 12 h session. The 12-core 4–6 h build
may not fit in 12 h on 4 cores, and `/kaggle/working` saves only 20 GB.
If you try: use `--jobs 4`, save `build.log` + partial outputs to
`/kaggle/working`, and treat it as an experiment, not the main plan.
Do not burn GPU quota — the compiler build is CPU work.

## Safety checklist

- Never share Bazel/AnTT caches with untrusted people/jobs (upstream warning).
- `--unproved` builds are for iteration only, never production.
- Final `build/rattle` is not verified (links AnTT+musl) — see
  `docs/PRODUCTION.md`.
- Delete/terminate the machine the same day; check the invoice after.
