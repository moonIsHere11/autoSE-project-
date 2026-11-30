"""Orchestrator end to end with the replay LLM and a fake verifier (git + javac, no Docker, no network).
python3 -m unittest tests.migrate.test_orchestrator -v"""
import json
import subprocess
import unittest

from migrate.gate import Gate
from migrate.kbstage import KbFacts
from migrate.ledger import write_report
from migrate.orchestrator import Orchestrator
from migrate.replay import ReplayLLM
from tests.migrate.helpers import FakeRunner, cleanup, make_project


def git(p, *args):
    return subprocess.run(["git", *args], cwd=p.migrated, capture_output=True, text=True).stdout


class SharedPackageTests(unittest.TestCase):
    """Two independent packages in one Java package: restoring one's green snapshot must not delete the other's
    merged class, and neither snapshot may contain the other's class."""

    def setUp(self):
        self.p, self.replay = make_project(modules={"m01": ("billing", ["DATEFMT", "BILLING", "REPORT"])})

    def tearDown(self):
        cleanup(self.p)

    def test_independent_packages_in_one_java_package(self):
        runner = FakeRunner()
        gate = Gate(self.p, KbFacts(self.p.kb, self.p.source), runner=runner)
        orch = Orchestrator(self.p, ReplayLLM(str(self.replay)), gate=gate, log=lambda *a: None)
        orch.p.config["orchestrator"]["workers"] = 1
        result = orch.run()
        self.assertEqual(result["packages"], {"merged": ["WP-BILLING", "WP-DATEFMT", "WP-REPORT"]})
        d = self.p.migrated / "src/main/java/app/billing"
        self.assertEqual(sorted(f.name for f in d.glob("*.java")),
                         ["Billing.java", "Datefmt.java", "Report.java", "package-info.java"])
        from pathlib import Path
        for c in runner.calls:
            names = {f.name for f in Path(c["target"]).rglob("*.java")}
            if c["units"] == "REPORT":
                self.assertNotIn("Datefmt.java", names)


class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.p, self.replay = make_project()

    def tearDown(self):
        cleanup(self.p)

    def run_orch(self, runner, **kw):
        gate = Gate(self.p, KbFacts(self.p.kb, self.p.source), runner=runner)
        orch = Orchestrator(self.p, ReplayLLM(str(self.replay)), gate=gate, log=lambda *a: None, **kw)
        return orch.run()

    def test_full_run_leaf_first_with_counterexample_repair(self):
        runner = FakeRunner()
        result = self.run_orch(runner)
        self.assertEqual(result["packages"], {"merged": ["WP-BILLING", "WP-DATEFMT", "WP-REPORT"]})
        # callee merged before caller
        log = git(self.p, "log", "--format=%s", "--first-parent", "main")
        self.assertLess(log.index("merge WP-BILLING"), log.index("merge WP-DATEFMT"))  # newest first
        # planted bug: first submission red with the bug, second green and fixed; main has the fixed code
        billing_calls = [c for c in runner.calls if c["units"] == "BILLING"]
        self.assertGreaterEqual(len(billing_calls), 2)
        merged = (self.p.migrated / "src/main/java/app/billing/Billing.java").read_text()
        self.assertIn("(rc + 41)", merged)
        self.assertIn("package app.billing;", merged)
        ev = json.loads((self.p.migrated / "verification" / "WP-BILLING.json").read_text())
        self.assertEqual(len(ev["counterexamples"]), 1)
        self.assertEqual(ev["counterexamples"][0]["counterexample"]["expected"], {"stdout": "TOTAL 41"})
        self.assertEqual(ev["review"]["verdict"], "approve")
        # module gates ran once every package of the module was merged
        st = self.p.state()
        self.assertEqual({m: s["status"] for m, s in st["modules"].items()}, {"m01": "green", "m02": "green"})
        module_calls = [c for c in runner.calls if "module-" in c["out"]]
        self.assertEqual(sorted(c["units"] for c in module_calls), ["BILLING,DATEFMT", "REPORT"])
        # worktrees cleaned, branches kept
        self.assertFalse(any(self.p.worktrees.glob("WP-*")))
        self.assertIn("wp/WP-BILLING", git(self.p, "branch"))

    def test_cobol_view_holds_closure_only(self):
        runner = FakeRunner()
        self.run_orch(runner)
        call = next(c for c in runner.calls if c["units"] == "BILLING")
        from pathlib import Path
        names = sorted(f.name for f in Path(call["cobol"]).iterdir())
        self.assertEqual(names, ["BILLING.cbl", "COMMON.cpy", "DATEFMT.cbl"])
        second = [c for c in runner.calls if c["units"] == "BILLING"][1]
        self.assertTrue(second["previous"].endswith("S-0001/verifier/report.json"))  # rotates the seed

    def test_failed_callee_blocks_caller(self):
        runner = FakeRunner({"DATEFMT": ["red"]}, bug_marker="NO-BUG")
        result = self.run_orch(runner)
        self.assertEqual(result["packages"]["failed"], ["WP-DATEFMT"])
        self.assertEqual(result["packages"]["blocked"], ["WP-BILLING"])
        self.assertEqual(result["packages"]["merged"], ["WP-REPORT"])
        self.assertFalse((self.p.migrated / "src/main/java/app/billing/Datefmt.java").exists())
        self.assertIn("NOT verified", git(self.p, "log", "--format=%s", "wp/WP-DATEFMT"))
        self.assertEqual(self.p.state()["modules"]["m01"]["status"], "nothing merged")

    def test_resume_retries_failed_and_keeps_merged(self):
        self.run_orch(FakeRunner({"DATEFMT": ["red"]}, bug_marker="NO-BUG"))
        merges_before = git(self.p, "log", "--format=%s", "--first-parent", "main").count("merge WP-REPORT")
        self.p.update_state(lambda st: st["modules"].pop("m01"))
        result = self.run_orch(FakeRunner(), retry_failed=True)
        self.assertEqual(result["packages"], {"merged": ["WP-BILLING", "WP-DATEFMT", "WP-REPORT"]})
        self.assertEqual(git(self.p, "log", "--format=%s", "--first-parent", "main").count("merge WP-REPORT"),
                         merges_before)

    def test_ledger_and_report(self):
        self.run_orch(FakeRunner())
        report = write_report(self.p).read_text()
        ledger = json.loads((self.p.root / "ledger.json").read_text())
        self.assertEqual(ledger["totals"], {"proven": 1, "bounded": 1, "tested": 1, "unchecked": 0})
        self.assertTrue(ledger["programs"]["BILLING"]["composed"])
        self.assertFalse(ledger["programs"]["REPORT"]["composed"])
        self.assertIn("Counterexample-guided repair", report)
        self.assertIn("TOTAL 41", report)
        self.assertIn("replay", report)

    def test_snapshot_holds_own_and_callee_classes_only(self):
        runner = FakeRunner()
        self.run_orch(runner)
        from pathlib import Path
        for c in runner.calls:
            if "module-" in c["out"]:
                continue
            files = sorted(f.name for f in (Path(c["target"]) / "src" / "main").rglob("*.java") if f.name != "package-info.java")
            want = {"DATEFMT": ["Datefmt.java"], "BILLING": ["Billing.java", "Datefmt.java"],
                    "REPORT": ["Report.java"]}[c["units"]]
            self.assertEqual(files, want, c["units"])

    def test_scaffold(self):
        self.run_orch(FakeRunner())
        agents = (self.p.migrated / "AGENTS.md").read_text()
        self.assertIn("public static int call(byte[]... args)", agents)
        self.assertIn("app.billing", agents)
        self.assertTrue((self.p.migrated / "src/main/java/app/reports/package-info.java").exists())
        self.assertIn("wave 0", git(self.p, "log", "--format=%s", "main"))


if __name__ == "__main__":
    unittest.main()
