"""A tiny estate with a hand-made KB, a plan and an order, so the orchestrator can run without Phase 0, Docker or
an LLM. Programs: DATEFMT (subprogram), BILLING (CALLs DATEFMT), REPORT (independent). Modules: billing, reports."""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path


from planner.architecture.plan import ArchitecturePlan, Assignment, Module
from planner.kb import Program
from planner.ordering import make_order

COBOL = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. {pid}.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-X PIC 9(3) VALUE 0.
       PROCEDURE DIVISION{using}.
       MAIN-PARA.
           {body}
           {stop}.
"""
JAVA = {
    "Datefmt": "package app;\n\npublic class Datefmt {\n    long wsX;\n    public static int call(byte[]... args) "
               "{ return 0; }\n    void mainPara() { wsX = 1; }\n}\n",
    "Billing": "package app;\n\npublic class Billing {\n    long wsX;\n    public static void main(String[] a) "
               "{ int rc = Datefmt.call(new byte[3]); System.out.println(\"TOTAL \" + (rc + 41)); }\n}\n",
    "Report": "package app;\n\npublic class Report {\n    public static void main(String[] a) "
              "{ System.out.println(\"REPORT\"); }\n}\n",
}
BUGS = {"BILLING": [{"file": "Billing.java", "find": "(rc + 41)", "replace": "(rc + 40)"}]}
CALLS = {"DATEFMT": [], "BILLING": ["DATEFMT"], "REPORT": []}
MODULES = {"m01": ("billing", ["DATEFMT", "BILLING"]), "m02": ("reports", ["REPORT"])}


class StubKb:
    def __init__(self, calls=None):
        self._programs = [Program(p, f"{p}.cbl", 9, "batch", 1.0, calls=tuple(c)) for p, c in (calls or CALLS).items()]

    def programs(self):
        return list(self._programs)

    def kb_version(self):
        return "kbtest"


def make_project(root: Path | None = None, config: dict | None = None, modules: dict | None = None,
                 calls: dict | None = None, scope: dict | None = None, sources: dict | None = None,
                 java: dict | None = None, qa: dict | None = None, bugs: dict | None = None):
    """Returns (Project, replay_dir). The run directory has source/, kb/, plan/ and config.yaml."""
    from migrate.project import Project
    calls = calls or CALLS
    root = Path(root or tempfile.mkdtemp(prefix="migrate-test-"))
    src = root / "in"
    src.mkdir(parents=True)
    for pid in calls:
        if sources and pid in sources:
            (src / f"{pid}.cbl").write_text(sources[pid])
            continue
        using = " USING LK-DATE" if pid == "DATEFMT" else ""
        body = "CALL 'DATEFMT' USING WS-X" if pid == "BILLING" else "DISPLAY 'HI'"
        (src / f"{pid}.cbl").write_text(COBOL.format(pid=pid, using=using, body=body,
                                                    stop="GOBACK" if using else "STOP RUN"))
    (src / "COMMON.cpy").write_text("       01 COMMON-REC PIC X(10).\n")
    cfg = {"harness": {"llm": {"adapter": "replay"}}, "orchestrator": {"workers": 2, "reviewer": True},
           "budgets": {"attempts_per_package": 3, "steps_per_package": 30, "check_retries_on_error": 1}}
    for k, v in (config or {}).items():
        cfg[k] = {**cfg.get(k, {}), **v} if isinstance(v, dict) else v
    p = Project.create(src, root / "run", cfg)
    kb = p.kb / "source"
    kb.mkdir(parents=True)
    inv = [{"path": f"{pid}.cbl", "kind": "program", "programs": [pid], "calls": c, "copybooks": [],
            "parse_status": "strict", "lines": 9} for pid, c in calls.items()]
    inv.append({"path": "COMMON.cpy", "kind": "copybook", "programs": [], "calls": [], "copybooks": []})
    (kb / "inventory.json").write_text(json.dumps({"schema_version": "1.1", "files": inv}))
    units = [{"unit_id": f"{pid}.MAIN-PARA", "program": pid, "kind": "paragraph", "performs": [],
              "calls": c, "hazards": [], "span": {"file": f"{pid}.cbl", "start_line": 7, "end_line": 9}}
             for pid, c in calls.items()]
    (kb / "units.json").write_text(json.dumps(units))
    fields = [{"program": pid, "name": "WS-X", "level": 1, "pic": "9(3)", "usage": "DISPLAY", "offset": 0,
               "byte_length": 3, "section": "working-storage", "semantic_type": {"kind": "decimal", "scale": 0}}
              for pid in calls]
    (kb / "data_dictionary.json").write_text(json.dumps(fields))
    (kb / "call_graph.json").write_text(json.dumps({"edges": []}))
    (kb / "data_flow.json").write_text(json.dumps({"fields": [], "files": []}))
    (p.kb / "manifest.json").write_text(json.dumps({"kb_version": "kbtest" + "0" * 58}))
    modules = modules or MODULES
    plan = ArchitecturePlan(modules=[Module(mid, name, f"{name} purpose", "domain",
                                            [Assignment(x, 1.0) for x in progs]) for mid, (name, progs) in modules.items()])
    plan.layout = {mid: f"src/main/java/app/{name}/" for mid, (name, _) in modules.items()}
    order = make_order(plan, StubKb(calls), scope=scope)
    p.plan_dir.mkdir()
    (p.plan_dir / "architecture.json").write_text(json.dumps(plan.to_dict()))
    (p.plan_dir / "order.json").write_text(json.dumps(order.to_dict()))
    for s in ("notes", "kb", "plan"):
        p.set_stage(s)
    replay = root / "replay"
    (replay / "java").mkdir(parents=True)
    for cls, text in (java or JAVA).items():
        (replay / "java" / f"{cls}.java").write_text(text)
    (replay / "qa").mkdir()
    for name, text in (qa or {}).items():
        (replay / "qa" / name).write_text(text)
    (replay / "bugs.json").write_text(json.dumps(BUGS if bugs is None else bugs))
    return p, replay


class FakeRunner:
    """Stands in for the verifier subprocess. `script` maps a program list (comma-joined) to a list of verdicts
    used in order (the last one repeats); default green. A red verdict carries a counterexample when the target
    contains a planted-bug marker. Writes a minimal verifier report.json for the ledger."""

    def __init__(self, script: dict[str, list[str]] | None = None, bug_marker: str = "(rc + 40)"):
        self.script = {k: list(v) for k, v in (script or {}).items()}
        self.calls: list[dict] = []
        self.bug_marker = bug_marker

    def __call__(self, args: dict) -> dict:
        self.calls.append(args)
        target = Path(args["target"])
        code = "\n".join(f.read_text() for f in target.rglob("*.java"))
        seq = self.script.get(args["units"])
        verdict = (seq.pop(0) if len(seq) > 1 else seq[0]) if seq else "green"
        if self.bug_marker in code:
            verdict = "red"
        out = Path(args["out"]) / "verifier"
        out.mkdir(parents=True, exist_ok=True)
        units = [{"id": f"{u}::MAIN-PARA", "program": u, "evidence": ["T0", "T1"] + (["T2b"] if u != "BILLING" else []),
                  "tiers": {"T1": {"status": "PASS", "cases_run": 10},
                            "T2": {"status": "PASS" if u != "BILLING" else "NOT_APPLICABLE",
                                   "reason": None if u != "BILLING" else "T2b: CALL DATEFMT: covered by T1",
                                   "sub": {"T2b": {"bound": "complete" if u == "DATEFMT" else "unwind 4"}}}}}
                 for u in args["units"].split(",")]
        (out / "report.json").write_text(json.dumps({"units": units}))
        findings = []
        if verdict == "red":
            findings = [{"severity": "blocker", "category": "behavior_mismatch", "unit_id": "BILLING::MAIN-PARA",
                         "message": "VALUE_MISMATCH stdout line 1", "location": None, "kb_refs": [],
                         "counterexample": {"inputs": {"WS-X": "0"}, "expected": {"stdout": "TOTAL 41"},
                                            "actual": {"stdout": "TOTAL 40"}}}]
        return {"verdict": verdict, "summary": f"fake verifier: {verdict}", "findings": findings, "units": [],
                "report": str(out / "report.json")}


def cleanup(p) -> None:
    shutil.rmtree(p.root.parent, ignore_errors=True)
