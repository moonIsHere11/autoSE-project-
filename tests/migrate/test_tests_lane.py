"""Tests lane end to end: a program the verifier cannot run (EXEC SQL) is migrated anyway. QA writes the Ports
contract and tests first, the engineer implements against them, the gate compiles and runs QA's tests (JDK 17 in
the toolchain image, so this test needs Docker), and a planted bug is caught by QA's tests and repaired.
python3 -m unittest tests.migrate.test_tests_lane -v"""
import json
import subprocess
import unittest

from migrate.gate import Gate
from migrate.kbstage import KbFacts
from migrate.orchestrator import Orchestrator
from migrate.replay import ReplayLLM
from tests.migrate.helpers import FakeRunner, cleanup, make_project

SQL_COBOL = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. ACCTSQL.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-BAL PIC S9(9) COMP-3.
       PROCEDURE DIVISION.
       MAIN-PARA.
           EXEC SQL SELECT BAL INTO :WS-BAL FROM ACCT WHERE ID = 'A1' END-EXEC
           IF SQLCODE = 100 DISPLAY 'NOT FOUND' MOVE 4 TO RETURN-CODE
           ELSE DISPLAY 'BALANCE ' WS-BAL END-IF
           STOP RUN.
"""
PORTS = """package app;

public final class AcctsqlPorts {
    public interface Db {
        /** SELECT BAL FROM ACCT WHERE ID = :id; Long.MIN_VALUE when not found (SQLCODE 100). */
        long balanceOf(String id);
    }

    public static final class Env {
        public Db db;
    }
}
"""
TEST = """package app;

import testkit.Check;

public class AcctsqlTest {
    public static void main(String[] a) {
        Check.test("found", () -> {
            AcctsqlPorts.Env env = new AcctsqlPorts.Env();
            env.db = id -> 1234;
            int[] rc = new int[1];
            String out = Check.stdout(() -> rc[0] = Acctsql.run(env, new String[0]));
            Check.eq("rc", 0, rc[0]);
            Check.eq("stdout", "BALANCE 1234\\n", out);
        });
        Check.test("not found", () -> {
            AcctsqlPorts.Env env = new AcctsqlPorts.Env();
            env.db = id -> Long.MIN_VALUE;
            int[] rc = new int[1];
            String out = Check.stdout(() -> rc[0] = Acctsql.run(env, new String[0]));
            Check.eq("rc", 4, rc[0]);
            Check.eq("stdout", "NOT FOUND\\n", out);
        });
        Check.exit();
    }
}
"""
IMPL = """package app;

public class Acctsql {
    long wsBal;

    public static int run(AcctsqlPorts.Env env, String[] args) {
        long bal = env.db.balanceOf("A1");
        if (bal == Long.MIN_VALUE) {
            System.out.println("NOT FOUND");
            return 4;
        }
        System.out.println("BALANCE " + bal);
        return 0;
    }

    public static void main(String[] args) {
        AcctsqlPorts.Env env = new AcctsqlPorts.Env();
        env.db = id -> Long.MIN_VALUE;  // production adapter: JDBC, not configured here
        System.exit(run(env, args));
    }
}
"""


def git(p, *args):
    return subprocess.run(["git", *args], cwd=p.migrated, capture_output=True, text=True).stdout


class TestsLaneTests(unittest.TestCase):
    def setUp(self):
        self.p, self.replay = make_project(
            modules={"m01": ("acct", ["ACCTSQL"])}, calls={"ACCTSQL": []},
            scope={"ACCTSQL": "uses EXEC SQL"}, sources={"ACCTSQL": SQL_COBOL},
            java={"Acctsql": IMPL}, qa={"AcctsqlPorts.java": PORTS, "AcctsqlTest.java": TEST},
            bugs={"ACCTSQL": [{"file": "Acctsql.java", "find": "return 4;", "replace": "return 0;"}]})

    def tearDown(self):
        cleanup(self.p)

    def test_qa_first_then_engineer_against_frozen_tests(self):
        runner = FakeRunner()
        gate = Gate(self.p, KbFacts(self.p.kb, self.p.source), runner=runner)
        result = Orchestrator(self.p, ReplayLLM(str(self.replay)), gate=gate, log=lambda *a: None).run()
        self.assertEqual(result["packages"], {"merged": ["WP-ACCTSQL"]}, json.dumps(self.p.state(), default=str)[:2000])
        self.assertEqual(runner.calls, [])  # the verifier never ran: tests lane
        ev = json.loads((self.p.migrated / "verification" / "WP-ACCTSQL.json").read_text())
        self.assertEqual(ev["lane"], "tests")
        self.assertEqual([s["verdict"] for s in ev["submissions"]], ["red", "green"])  # the planted bug was caught
        self.assertIn("rc: expected <4> but was <0>", ev["test_failures"][0]["message"])
        main = self.p.migrated / "src"
        self.assertEqual((main / "test/java/app/acct/AcctsqlTest.java").read_text(),
                         TEST.replace("package app;", "package app.acct;"))  # QA's tests merged unchanged
        self.assertIn("return 4;", (main / "main/java/app/acct/Acctsql.java").read_text())
        log = git(self.p, "log", "--format=%s", "wp/WP-ACCTSQL")
        self.assertLess(log.index("migrate ACCTSQL"), log.index("QA contract and tests"))  # QA committed first
        self.assertEqual(self.p.state()["modules"]["m01"]["status"], "no verified-lane package merged")


if __name__ == "__main__":
    unittest.main()
