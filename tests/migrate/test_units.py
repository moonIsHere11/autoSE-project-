"""Unit tests for the migrate package pieces.  python3 -m unittest tests.migrate.test_units -v"""
import json
import tempfile
import unittest
from pathlib import Path

from migrate.gate_runner import unit_blockers
from migrate.kbstage import KbFacts, Overlay
from migrate.llms import AnthropicLLM, make_llm
from migrate.notes import Notes, parse_file
from migrate.replay import ReplayLLM
from migrate.tools import WorkContext, pascal
from tests.harness.helpers import call
from tests.migrate.helpers import cleanup, make_project


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.p, _ = make_project()
        self.facts = KbFacts(self.p.kb, self.p.source)
        self.ov = Overlay(self.p.root / "kb_overlay", self.facts.version)

    def tearDown(self):
        cleanup(self.p)

    def test_curation(self):
        self.ov.add_finding("WP-BILLING", "business_rule", "BILLING", "adds 41 to the callee's return code",
                            ["src:BILLING.cbl:8", "program:BILLING"])
        self.ov.add_finding("WP-BILLING", "missing_fact", "BILLING", "no evidence", [])
        self.ov.add_finding("WP-BILLING", "wrong_fact", "BILLING", "bad line", ["src:BILLING.cbl:999"])
        self.ov.add_finding("WP-BILLING", "verifier_gap", "BILLING", "JBMC timed out", ["program:BILLING"])
        self.assertIn("ERROR", self.ov.add_finding("x", "gossip", "s", "d", []))
        v0 = self.ov.version()
        counts = self.ov.curate(self.facts)
        self.assertEqual(counts, {"accepted": 1, "rejected": 2, "for_human": 1})
        self.assertNotEqual(self.ov.version(), v0)
        learned = self.ov.learned()
        self.assertEqual([f["programs"] for f in learned], [["BILLING"]])
        self.assertEqual(len(self.ov.learned_for(["BILLING"])), 1)
        self.assertEqual(self.ov.learned_for(["REPORT"]), [])
        self.assertEqual(self.ov.curate(self.facts), {"accepted": 0, "rejected": 0, "for_human": 0})  # idempotent

    def test_evidence_refs(self):
        ok = Overlay._evidence_ok
        self.assertTrue(ok("unit:BILLING.MAIN-PARA", self.facts))
        self.assertTrue(ok("field:BILLING.WS-X", self.facts))
        self.assertFalse(ok("field:BILLING.NOPE", self.facts))
        self.assertFalse(ok("src:../config.yaml:1", self.facts))
        self.assertFalse(ok("job:NIGHTLY", self.facts))

    def test_notes_link(self):
        notes = Notes(self.p.root / "kb_overlay" / "notes.json")
        notes.add(["BILLING adds a fixed 41", "amounts are in rupees", "DATEFMTX is not a program"])
        notes.link(self.facts.program_ids())
        self.assertEqual([n["programs"] for n in notes.all()], [["BILLING"], [], []])
        self.assertEqual(len(notes.for_programs(["REPORT"])), 2)  # global notes reach everyone

    def test_kb_facts(self):
        self.assertEqual(self.facts.calls("BILLING"), ["DATEFMT"])
        self.assertTrue(self.facts.is_subprogram("DATEFMT"))
        self.assertIn("MAIN-PARA", self.facts.describe_program("BILLING"))
        self.assertIn("ERROR", self.facts.describe_program("NOPE"))
        self.assertIn("PIC 9(3)", self.facts.describe_fields("BILLING"))
        (self.p.source / "SQLPGM.cbl").write_text("       PROCEDURE DIVISION.\n           EXEC SQL SELECT 1 END-EXEC.\n")
        inv = json.loads((self.p.kb / "source" / "inventory.json").read_text())
        inv["files"].append({"path": "SQLPGM.cbl", "kind": "program", "programs": ["SQLPGM"], "parse_status": "strict"})
        inv["files"].append({"path": "BAD.cbl", "kind": "program", "programs": ["BAD"], "parse_status": "failed",
                             "parse_reason": "cobc -E: syntax error"})
        (self.p.kb / "source" / "inventory.json").write_text(json.dumps(inv))
        scope = KbFacts(self.p.kb, self.p.source).scope()
        self.assertEqual(scope["SQLPGM"], "uses EXEC SQL")
        self.assertIn("strict COBOL front end", scope["BAD"])
        self.assertNotIn("BILLING", scope)


class WriteGuardTests(unittest.TestCase):
    def setUp(self):
        self.p, _ = make_project()
        from planner.ordering import MigrationOrder
        order = MigrationOrder.from_dict(json.loads((self.p.plan_dir / "order.json").read_text()))
        from migrate.gate import Gate
        facts = KbFacts(self.p.kb, self.p.source)
        self.ctx = WorkContext(self.p, facts, None, order, order.package("WP-BILLING"), self.p.root,
                               Gate(self.p, facts, runner=lambda a: {}), None)

    def tearDown(self):
        cleanup(self.p)

    def test_guard(self):
        r = self.ctx.write_refusal
        self.assertIsNone(r("src/main/java/app/billing/Billing.java"))
        self.assertIsNone(r("src/main/java/app/billing/BillingRecord.java"))  # helper with the class prefix
        self.assertIn("other packages", r("src/main/java/app/billing/Datefmt.java"))  # a callee: not ours
        self.assertIn("only write under", r("src/main/java/app/reports/Billing.java"))
        self.assertIn("relative", r("../escape/Billing.java"))
        self.assertIn("scaffold", r("src/main/java/app/billing/package-info.java"))
        self.assertIn("sub-directories", r("src/main/java/app/billing/x/Billing.java"))
        self.assertIn("only write under", r("AGENTS.md"))

    def test_owner_of(self):
        from migrate.gate import owner_of
        classes = {"Loan": "LOAN", "Loanbill": "LOANBILL"}
        self.assertEqual(owner_of("Loanbill.java", classes), "LOANBILL")
        self.assertEqual(owner_of("LoanRecord.java", classes), "LOAN")
        self.assertIsNone(owner_of("package-info.java", classes))
        self.assertIsNone(owner_of("Other.java", classes))

    def test_pascal(self):
        self.assertEqual(pascal("LOANCALC"), "Loancalc")
        self.assertEqual(pascal("PAY-CALC"), "PayCalc")


class GatePolicyTests(unittest.TestCase):
    def u(self, **tiers):
        reasons = [f"{k} {v['status']}" for k, v in tiers.items() if v["status"] not in ("PASS",)]
        return {"tiers": tiers, "acceptance": {"reasons": reasons}}

    def test_policy(self):
        P, F = {"status": "PASS"}, {"status": "FAIL"}
        self.assertEqual(unit_blockers(self.u(T0=P, T1=P, T2=P)), [])
        self.assertEqual(unit_blockers(self.u(T0=P, T1=P, T2={"status": "NOT_APPLICABLE"})), [])
        self.assertEqual(unit_blockers(self.u(T0=P, T1=P, T2={"status": "ERROR"})), [])   # tool limit, not a defect
        self.assertEqual(unit_blockers(self.u(T0=P, T1=P, T2=F)), ["T2 FAIL"])             # counterexample blocks
        self.assertTrue(unit_blockers(self.u(T0=P, T1=F)))
        self.assertTrue(unit_blockers(self.u(T0=F, T1={"status": "SKIPPED"})))
        cov = {"tiers": {"T0": P, "T1": P}, "acceptance": {"reasons": ["T1 paragraph coverage 0.50 < threshold 0.80"]}}
        self.assertEqual(unit_blockers(cov), [])


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.p, self.replay = make_project()

    def tearDown(self):
        cleanup(self.p)

    def test_bug_then_fix(self):
        llm = ReplayLLM(str(self.replay))
        brief = ("# Work package WP-BILLING\n- COBOL `BILLING` (BILLING.cbl) -> `src/main/java/app/billing/Billing.java`, "
                 "class `app.billing.Billing` (main program)\n- `DATEFMT` -> `app.util.Datefmt` (`import app.util.Datefmt;`)")
        msgs = [{"role": "system", "content": ""}, {"role": "user", "content": brief}]

        def step(result):
            msg, _ = llm.chat(msgs, [])
            msgs.append(msg)
            for c in msg.get("tool_calls") or []:
                msgs.append({"role": "tool", "tool_call_id": c["id"], "content": result})
            return msg

        m = step("facts")
        self.assertEqual(m["tool_calls"][0]["function"]["name"], "kb_program")
        m = step("wrote")
        first = json.loads(m["tool_calls"][0]["function"]["arguments"])["content"]
        self.assertIn("(rc + 40)", first)                      # planted bug on the first write
        self.assertIn("package app.billing;", first)
        self.assertIn("import app.util.Datefmt;", first)
        self.assertEqual(step("exit=0 (build ok)")["tool_calls"][0]["function"]["name"], "build")
        self.assertEqual(step("Submission S-0001: verdict=RED\n  counterexample: inputs={} expected=41 actual=40")
                         ["tool_calls"][0]["function"]["name"], "submit")
        m = step("noted")
        self.assertEqual(m["tool_calls"][0]["function"]["name"], "notes")
        m = step("wrote")
        fixed = json.loads(m["tool_calls"][0]["function"]["arguments"])["content"]
        self.assertIn("(rc + 41)", fixed)


class LlmTests(unittest.TestCase):
    def test_anthropic_conversion(self):
        msgs = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "task"},
                {"role": "assistant", "content": "", "tool_calls": [call("a", {"x": 1}, 1)["tool_calls"][0],
                                                                    call("b", {}, 2)["tool_calls"][0]]},
                {"role": "tool", "tool_call_id": "c1", "content": "ra"},
                {"role": "tool", "tool_call_id": "c2", "content": "rb"}]
        system, out = AnthropicLLM.convert(msgs)
        self.assertEqual(system, "SYS")
        self.assertEqual([m["role"] for m in out], ["user", "assistant", "user"])
        self.assertEqual([b["type"] for b in out[1]["content"]], ["tool_use", "tool_use"])
        self.assertEqual(out[1]["content"][0]["input"], {"x": 1})
        self.assertEqual([b["tool_use_id"] for b in out[2]["content"]], ["c1", "c2"])  # one message for all results

    def test_make_llm(self):
        self.assertTrue(make_llm("replay:demo/replay").model.startswith("replay"))
        self.assertEqual(make_llm({"adapter": "openai", "model": "m"}).model, "m")
        from harness.llm import LLMError
        with self.assertRaises(LLMError):
            make_llm("nope:x")


class NotesFileTests(unittest.TestCase):
    def test_parse(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("# comment\n- first note\n\nsecond note\n")
        self.assertEqual(parse_file(Path(f.name)), ["first note", "second note"])


if __name__ == "__main__":
    unittest.main()


class ClaudeCodeAdapterTests(unittest.TestCase):
    def test_render_and_parse_with_fake_cli(self):
        import os
        import stat
        from migrate.llms import ClaudeCodeLLM
        d = Path(tempfile.mkdtemp())
        fake = d / "claude"
        fake.write_text("#!/bin/sh\ncat > " + str(d / "prompt.txt") + "\n"
                        "echo '{\"is_error\": false, \"usage\": {\"input_tokens\": 10, \"cache_read_input_tokens\": 5, "
                        "\"output_tokens\": 7}, \"structured_output\": {\"content\": \"reading\", \"tool_calls\": "
                        "[{\"name\": \"read_source\", \"arguments\": {\"path\": \"A.cbl\"}}]}}'\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        llm = ClaudeCodeLLM(cli=str(fake))
        msgs = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "the brief"},
                call("build", {}, 1), {"role": "tool", "tool_call_id": "c1", "content": "exit=0 (build ok)"}]
        tools = [{"type": "function", "function": {"name": "read_source", "description": "read",
                                                   "parameters": {"type": "object"}}}]
        msg, usage = llm.chat(msgs, tools)
        self.assertEqual(json.loads(msg["tool_calls"][0]["function"]["arguments"]), {"path": "A.cbl"})
        self.assertEqual(usage, {"prompt_tokens": 15, "completion_tokens": 7})
        prompt = (d / "prompt.txt").read_text()
        self.assertIn("the brief", prompt)
        self.assertIn("-> build({})", prompt)
        self.assertIn("RESULT of build", prompt)
        system, _ = ClaudeCodeLLM.render(msgs, tools)
        self.assertTrue(system.startswith("SYS") and "read_source" in system)
        os.environ.pop("X", None)

    def test_parse_json_reply(self):
        from migrate.llms import parse_json_reply
        self.assertEqual(parse_json_reply('```json\n{"tool_calls": []}\n```'), {"tool_calls": []})
        self.assertEqual(parse_json_reply('ok {bad} then {"a": {"b": 1}}'), {"a": {"b": 1}})
        self.assertIsNone(parse_json_reply("no json here"))
