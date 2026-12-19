#!/usr/bin/env python3
"""Production Pack tests: preflight, jobs, dry-run plan, packaging, bench.
Never runs the upstream bootstrap or any upstream code."""
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "production"))
sys.path.insert(0, str(ROOT / "bench"))
import bootstrap_compiler as bc
import package_release as pr
import compare_languages as cl


class JobsTest(unittest.TestCase):
    def test_ram_aware(self):
        self.assertEqual(bc.recommended_jobs(12, 32), 8)
        self.assertEqual(bc.recommended_jobs(4, 7.8), 1)
        self.assertEqual(bc.recommended_jobs(16, 64), 16)
        self.assertEqual(bc.recommended_jobs(8, None), 4)
        self.assertGreaterEqual(bc.recommended_jobs(1, 1), 1)


class PreflightTest(unittest.TestCase):
    def test_shape_and_fixes(self):
        pf = bc.preflight(ROOT / "no-such-tree")
        names = {c["check"] for c in pf["checks"]}
        for expected in ("os-arch", "avx2", "cores", "ram", "disk", "gcc",
                         "bazel", "rustup", "bash>=4.4", "upstream-tree", "x86-model"):
            self.assertIn(expected, names)
        for c in pf["checks"]:
            self.assertIn(c["status"], ("PASS", "WARN", "FAIL"))
            if c["status"] == "FAIL":
                self.assertTrue(c["fix"], f"{c['check']} FAIL without fix command")
        self.assertIn(pf["verdict"], ("PASS", "WARN", "FAIL"))
        self.assertGreaterEqual(pf["recommended_jobs"], 1)

    def test_dry_run_and_check_only_run_nothing(self):
        for flag in ("--dry-run", "--check-only"):
            r = subprocess.run([sys.executable, str(ROOT / "production/bootstrap_compiler.py"),
                                "--tree", str(ROOT / "no-such-tree"), flag],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("nothing was built", r.stdout)
            self.assertIn("bootstrap.sh", r.stdout)

    def test_stage_plan_self_hosting(self):
        plan = bc.stage_plan(Path("rattle-full"), rebuild=False, jobs=8)
        stages = [s["stage"] for s in plan]
        self.assertEqual(stages, ["antt-cargo", "first-compiler", "self-host-x4",
                                  "byte-compare", "smoke"])
        self.assertEqual(plan[0]["command"], ["./bootstrap.sh"])
        plan2 = bc.stage_plan(Path("rattle-full"), rebuild=True, jobs=8)
        self.assertEqual(plan2[0]["command"], ["./bootstrap.sh", "build/rattle"])


class PackageTest(unittest.TestCase):
    def test_package_dummy_binary(self):
        with tempfile.TemporaryDirectory() as td:
            dummy = Path(td) / "rattle"
            dummy.write_bytes(b"dummy-compiler-bytes")
            out = Path(td) / "dist"
            result = pr.package(dummy, out)
            tar_path = Path(result["tarball"])
            self.assertTrue(tar_path.is_file())
            self.assertEqual(result["sha256"],
                             hashlib.sha256(tar_path.read_bytes()).hexdigest())
            with tarfile.open(tar_path) as tar:
                names = tar.getnames()
                for expected in ("bin/rattle", "install.sh", "README-RELEASE.md",
                                 "SHA256SUMS", "sbom.json", "LICENSE", "NOTICE"):
                    self.assertIn(expected, names)
                sbom = json.loads(tar.extractfile("sbom.json").read())
                sums = tar.extractfile("SHA256SUMS").read().decode()
                readme = tar.extractfile("README-RELEASE.md").read().decode()
            self.assertEqual(sbom["upstream"]["commit"],
                             json.loads((ROOT / "upstream.lock.json").read_text())["commit"])
            self.assertFalse(sbom["compiler_verified"])
            self.assertIn("bin/rattle", sums)
            self.assertIn("RESEARCH PREVIEW", readme)
            self.assertIn("NOT verified", readme)


class BenchTest(unittest.TestCase):
    def test_workload_checksum_python(self):
        r = subprocess.run([sys.executable, str(ROOT / "bench/workloads/workload.py")],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.stdout.strip(), "fib=2178309 checksum=512352152")

    @unittest.skipUnless(shutil.which("gcc"), "gcc not present")
    def test_workload_checksum_c_matches_python(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "w"
            subprocess.run(["gcc", "-O3", "-o", str(exe),
                            str(ROOT / "bench/workloads/workload.c")],
                           check=True, capture_output=True, timeout=120)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.stdout.strip(), "fib=2178309 checksum=512352152")

    def test_harness_skips_missing_rattle_honestly(self):
        report = cl.run_all(runs=1)
        self.assertTrue(report["outputs_identical"])
        rattle = [r for r in report["results"] if r["language"].startswith("Rattle")]
        self.assertEqual(len(rattle), 1)
        if rattle[0]["status"] == "SKIPPED":
            self.assertIn("bootstrap", rattle[0]["reason"])
        md = cl.markdown(report)
        self.assertIn("Python", md)


if __name__ == "__main__":
    unittest.main()
