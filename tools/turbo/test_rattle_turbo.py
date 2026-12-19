#!/usr/bin/env python3
# Copyright 2026 Shiboshree Roy
# SPDX-License-Identifier: Apache-2.0
"""Tests for Rattle Turbo. Run: python3 -m unittest discover -s tools/turbo -v"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rattle_turbo as rt  # noqa: E402


class TestPlanner(unittest.TestCase):
    def test_area_mapping(self):
        self.assertEqual(rt.area_of("rattle/compiler/foo.rt"), "rattle")
        self.assertEqual(rt.area_of("rattle/docs/GUIDE.md"), "docs")
        self.assertEqual(rt.area_of("antt/src/lib.rs"), "antt")
        self.assertEqual(rt.area_of("x86-model/X86.lean"), "x86-model")
        self.assertEqual(rt.area_of("skills/rattle/SKILL.md"), "skills")
        self.assertEqual(rt.area_of("README.md"), "docs")
        self.assertEqual(rt.area_of("tools/turbo/rattle_turbo.py"), "turbo")
        self.assertEqual(rt.area_of("docs/ADVANCED.md"), "turbo")
        self.assertEqual(rt.area_of("some/random.bin"), "other")

    def test_docs_only_needs_no_compiler(self):
        plan = rt.build_plan(["README.md", "rattle/docs/GUIDE.md"])
        self.assertFalse(plan["needs_compiler_build"])
        self.assertIn("No compiler build", plan["verdict"])
        self.assertEqual(plan["steps"][0]["commands"], [])

    def test_turbo_only_is_fast_path(self):
        plan = rt.build_plan(["tools/turbo/rattle_turbo.py"])
        self.assertFalse(plan["needs_compiler_build"])
        cmds = " ".join(plan["steps"][0]["commands"])
        self.assertIn("unittest", cmds)

    def test_rattle_change_gives_narrow_bazel_target(self):
        plan = rt.build_plan(["rattle/library/std/src/lib.rt"])
        self.assertTrue(plan["needs_compiler_build"])
        cmds = " ".join(c for s in plan["steps"] for c in s["commands"])
        self.assertIn("bazel test //library/std/...", cmds)
        self.assertIn("--unproved", cmds)

    def test_compiler_change_warns_about_bootstrap(self):
        plan = rt.build_plan(["rattle/compiler/backend/x.rt"])
        note = " ".join(s["note"] for s in plan["steps"])
        self.assertIn("bootstrap", note.lower())

    def test_antt_and_x86_commands(self):
        plan = rt.build_plan(["antt/src/main.rs", "x86-model/Foo.lean"])
        cmds = " ".join(c for s in plan["steps"] for c in s["commands"])
        self.assertIn("cargo test", cmds)
        self.assertIn("lake build", cmds)

    def test_empty_plan(self):
        plan = rt.build_plan([])
        self.assertEqual(plan["changed_files"], [])
        self.assertFalse(plan["needs_compiler_build"])


class TestFingerprint(unittest.TestCase):
    def _tree(self, td):
        root = Path(td)
        (root / "a.txt").write_text("hello\n")
        (root / "sub").mkdir()
        (root / "sub" / "b.txt").write_text("world\n" * 100)
        (root / ".git").mkdir()
        (root / ".git" / "ignored").write_text("x")
        return root

    def test_cold_then_warm_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._tree(td)
            cold = rt.fingerprint(root, jobs=2)
            self.assertEqual(cold["files"], 2)
            self.assertEqual(cold["cache_hits"], 0)
            self.assertEqual(cold["hashed"], 2)
            warm = rt.fingerprint(root, jobs=2)
            self.assertEqual(warm["cache_hits"], 2)
            self.assertEqual(warm["hashed"], 0)
            self.assertEqual(cold["tree_digest"], warm["tree_digest"])

    def test_changed_file_misses_cache_and_changes_digest(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._tree(td)
            before = rt.fingerprint(root, jobs=1)
            (root / "a.txt").write_text("hello, changed and longer\n")
            after = rt.fingerprint(root, jobs=1)
            self.assertEqual(after["hashed"], 1)
            self.assertEqual(after["cache_hits"], 1)
            self.assertNotEqual(before["tree_digest"], after["tree_digest"])

    def test_no_cache_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._tree(td)
            data = rt.fingerprint(root, jobs=1, use_cache=False)
            self.assertEqual(data["hashed"], 2)
            self.assertFalse((root / rt.CACHE_NAME).exists())


class TestBench(unittest.TestCase):
    def test_stats(self):
        s = rt.bench_stats([0.1, 0.2, 0.3, 0.4, 1.0])
        self.assertEqual(s["runs"], 5)
        self.assertEqual(s["min"], 0.1)
        self.assertEqual(s["median"], 0.3)
        self.assertEqual(s["max"], 1.0)
        self.assertGreaterEqual(s["p95"], 0.4)

    def test_bench_runs_command(self):
        data = rt.bench(f'"{sys.executable}" -c "pass"', runs=3, warmup=1)
        self.assertEqual(data["runs"], 3)
        self.assertGreater(data["median"], 0)

    def test_bench_failure_raises(self):
        with self.assertRaises(RuntimeError):
            rt.bench(f'"{sys.executable}" -c "raise SystemExit(3)"', runs=1, warmup=0)

    def test_compare_verdicts(self):
        old = {"median": 1.0, "command": "old"}
        self.assertEqual(rt.compare_bench(old, {"median": 1.2})["verdict"], "REGRESSION")
        self.assertEqual(rt.compare_bench(old, {"median": 0.5})["verdict"], "IMPROVEMENT")
        self.assertEqual(rt.compare_bench(old, {"median": 1.02})["verdict"],
                         "NO SIGNIFICANT CHANGE")
        cmp_ = rt.compare_bench(old, {"median": 0.5})
        self.assertEqual(cmp_["change_pct"], -50.0)
        self.assertEqual(cmp_["speedup_x"], 2.0)


class TestAudit(unittest.TestCase):
    def test_audit_temp_tree(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "rattle").mkdir()
            (root / "rattle" / "a.rt").write_text("// TODO fix\n// FIXME later\n")
            (root / "big.bin").write_bytes(b"\0" * 5000)
            # Fake, obviously-test-only secret shape to prove detection;
            # audit must report file+line only, never the value.
            fake = "AKIA" + "TESTONLY12345678"
            (root / "cfg.txt").write_text(f"key = {fake}\n")
            data = rt.audit(root)
            self.assertEqual(data["files"], 3)
            self.assertEqual(data["todo_counts"]["TODO"], 1)
            self.assertEqual(data["todo_counts"]["FIXME"], 1)
            self.assertEqual(data["largest_files"][0]["file"], "big.bin")
            self.assertEqual(len(data["possible_secrets"]), 1)
            self.assertEqual(data["possible_secrets"][0]["file"], "cfg.txt")
            self.assertNotIn(fake, json.dumps(data))


class TestDoctorAndCheck(unittest.TestCase):
    def test_doctor_json_shape(self):
        with tempfile.TemporaryDirectory() as td:
            data = rt.doctor(Path(td))
            for key in ("os", "cpu_count", "ram_bytes", "disk_free_bytes",
                        "rattle_compiler_built", "tools", "hints"):
                self.assertIn(key, data)
            self.assertIn("bazel", data["tools"])
            self.assertFalse(data["rattle_compiler_built"])
            json.dumps(data)  # must be JSON-serialisable

    def test_check_parallel_pass_and_fail(self):
        ok = rt.run_checks([("a", f'"{sys.executable}" -c "pass"'),
                            ("b", f'"{sys.executable}" -c "pass"')], jobs=2)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["passed"], 2)
        bad = rt.run_checks([("x", f'"{sys.executable}" -c "raise SystemExit(1)"')], jobs=1)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["failed"], 1)

    def test_cli_version_and_plan_json(self):
        self.assertEqual(rt.main(["version"]), 0)
        self.assertEqual(
            rt.main(["plan", "--files", "README.md", "--json"]), 0)


class TestBootstrap(unittest.TestCase):
    def _load(self):
        import importlib.util
        path = Path(__file__).resolve().parents[2] / "bootstrap.py"
        if not path.is_file():
            self.skipTest("bootstrap.py not present")
        spec = importlib.util.spec_from_file_location("bootstrap", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_dry_run_commands_pin_commit(self):
        bs = self._load()
        cmds = bs.build_commands(Path("/tmp/x"), bs.DEFAULT_REPO,
                                 bs.DEFAULT_COMMIT, "rattle", "blob:none", 4)
        flat = [" ".join(c) for c in cmds]
        self.assertTrue(any("sparse-checkout set rattle skills" in c for c in flat))
        self.assertTrue(any("--filter=blob:none" in c and bs.DEFAULT_COMMIT in c
                            for c in flat))
        self.assertTrue(any("rev-parse HEAD" in c for c in flat))

    def test_full_profile_no_sparse(self):
        bs = self._load()
        cmds = bs.build_commands(Path("/tmp/x"), bs.DEFAULT_REPO,
                                 bs.DEFAULT_COMMIT, "full", "none", 0)
        self.assertFalse(any("sparse-checkout" in " ".join(c) for c in cmds))
        self.assertFalse(any("--filter" in " ".join(c) for c in cmds))

    def test_dry_run_main_clones_nothing(self):
        bs = self._load()
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "dest"
            rc = bs.main(["--dry-run", "--dest", str(dest),
                          "--overlay", str(Path(__file__).resolve().parents[2])])
            self.assertEqual(rc, 0)
            self.assertFalse(dest.exists())



class TestV3Subcommands(unittest.TestCase):
    def test_contracts_temp_tree(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "rattle" / "library").mkdir(parents=True)
            (root / "rattle" / "library" / "a.rt").write_text(
                "#[total]\npub fn f(x: u32) -> u32\n"
                "    requires { x < 10 }\n    ensures { result == x }\n{ x }\n"
                "pub fn g() { unsafe { } }\n")
            (root / "b.rt").write_text("pub fn h() {}\n")
            data = rt.contracts(root)
            self.assertEqual(data["files"], 2)
            self.assertEqual(data["functions"], 3)
            self.assertEqual(data["functions_with_contracts"], 1)
            self.assertEqual(data["requires"], 1)
            self.assertEqual(data["ensures"], 1)
            self.assertEqual(data["total"], 1)
            self.assertEqual(data["unsafe"], 1)
            self.assertAlmostEqual(data["contract_coverage"], 1 / 3, places=3)
            self.assertIn("rattle/library", data["by_area"])
            self.assertEqual(data["largest_by_contracts"][0]["contracts"], 2)
            json.dumps(data)

    def test_catalog_temp_and_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ex = root / "rattle" / "examples" / "zlib"
            ex.mkdir(parents=True)
            (ex / "README.md").write_text("z")
            (ex / "BUILD.bazel").write_text("x")
            tp = root / "rattle" / "tests" / "programs" / "cat"
            tp.mkdir(parents=True)
            (tp / "main.rt").write_text("fn main() {}")
            data = rt.catalog(root)
            self.assertEqual(data["total_entries"], 2)
            names = {e["name"] for g in data["groups"] for e in g["entries"]}
            self.assertEqual(names, {"zlib", "cat"})
            zlib = [e for g in data["groups"] for e in g["entries"]
                    if e["name"] == "zlib"][0]
            self.assertTrue(zlib["has_readme"] and zlib["has_build"])
            self.assertEqual(rt.catalog(root / "nope")["total_entries"], 0)

    def test_deps_temp_build_and_dot(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "library" / "std").mkdir(parents=True)
            (root / "library" / "std" / "BUILD.bazel").write_text(
                'rattle_library(\n    name = "std",\n'
                '    deps = ["//library/core", "@rattle//library/alloc"],\n)\n')
            (root / "BUILD.bazel").write_text(
                'rattle_binary(\n    name = "app",\n'
                '    deps = ["//library/std", "//library/core"],\n)\n')
            data = rt.deps(root)
            self.assertEqual(data["build_files"], 2)
            self.assertEqual(data["targets"], 2)
            self.assertEqual(data["total_dep_references"], 4)
            self.assertEqual(data["most_depended_upon"][0],
                             {"label": "//library/core", "references": 2})
            dot = rt.deps_dot(data)
            self.assertIn("digraph rattle_deps", dot)
            self.assertIn("//library/core", dot)
            json.dumps(data)

    def test_report_html_sections(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "x.rt").write_text("pub fn f() {}\n")
            html_text = rt.build_report(root)
            for section in ("Doctor", "Audit", "Fingerprint cache",
                            "Bench results", "Contracts",
                            "not security audited"):
                self.assertIn(section, html_text)
            self.assertNotIn("http://", html_text)
            self.assertNotIn("https://", html_text)
            out = root / "r.html"
            self.assertEqual(
                rt.main(["report", "--root", str(root), "--out", str(out)]), 0)
            self.assertIn("Rattle Turbo", out.read_text())

    def test_watch_once_baseline_then_change(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "README.md").write_text("hi\n")
            first = rt.watch_once(root)
            self.assertTrue(first["baseline"])
            self.assertEqual(first["changed_files"], [])
            second = rt.watch_once(root)
            self.assertFalse(second["baseline"])
            self.assertEqual(second["changed_files"], [])
            (root / "README.md").write_text("hi there, longer\n")
            third = rt.watch_once(root)
            self.assertEqual(third["changed_files"], ["README.md"])
            self.assertFalse(third["plan"]["needs_compiler_build"])
            self.assertEqual(rt.main(["watch", "--root", str(root), "--once"]), 0)

    def test_cli_new_subcommands_json(self):
        with tempfile.TemporaryDirectory() as td:
            for cmd in ("contracts", "catalog", "deps"):
                self.assertEqual(rt.main([cmd, "--root", td, "--json"]), 0)

    def test_healthcheck_skip_path(self):
        import importlib.util
        path = (Path(__file__).resolve().parents[2]
                / "production" / "healthcheck.py")
        if not path.is_file():
            self.skipTest("healthcheck.py not present")
        spec = importlib.util.spec_from_file_location("healthcheck", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as td:
            data = mod.healthcheck(Path(td))
            self.assertEqual(data["verdict"], "SKIPPED")
            self.assertFalse(data["compiler_present"])
            statuses = {c["name"]: c["status"] for c in data["checks"]}
            self.assertEqual(statuses["compiler-binary"], "SKIP")
            self.assertEqual(statuses["compiler-smoke"], "SKIP")
            json.dumps(data)
            self.assertEqual(mod.main(["--tree", td]), 0)


if __name__ == "__main__":
    unittest.main()
