"""The deterministic tech lead: no LLM in the control flow.

for each wave (leaf-first):
    run every ready package in parallel (one engineer agent each, in its own git worktree from current main):
        engineer writes + submits until the verifier says green (counterexamples come back as feedback)
        green -> the exact green snapshot is committed with its evidence -> reviewer comments (advisory)
              -> integrator merges into main (one lock) -> worktree removed
        not green -> WIP committed on the package branch (kept for humans), dependents become blocked
    wave boundary: the curator folds accepted KB findings into the overlay (new overlay version);
                   modules whose packages are all merged get a module gate (re-verify on main).
State is persisted after every transition, so `resume` continues where a run stopped.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from harness.context import Scratchpad
from planner.architecture.plan import ArchitecturePlan
from planner.ordering import MigrationOrder, WorkPackage

from .engineer import engineer, qa_author, review
from .gate import Gate, GateResult, owner_of
from .gitops import Repo
from .kbstage import KbFacts, Overlay
from .project import Project
from .scaffold import scaffold
from harness.registry import ToolRegistry

from .tools import WorkContext, register_qa_tools

TERMINAL = {"merged", "failed", "blocked", "skipped"}


class Orchestrator:
    def __init__(self, project: Project, llm, *, gate: Gate | None = None, log=print, reviewer_llm=None,
                 retry_failed: bool = False):
        self.p, self.llm, self.log = project, llm, log
        self.plan = ArchitecturePlan.from_dict(json.loads((project.plan_dir / "architecture.json").read_text()))
        self.order = MigrationOrder.from_dict(json.loads((project.plan_dir / "order.json").read_text()))
        self.facts = KbFacts(project.kb, project.source)
        self.overlay = Overlay(project.root / "kb_overlay", self.facts.version)
        self.gate = gate or Gate(project, self.facts)
        self.repo = Repo(project.migrated, project.worktrees)
        self.reviewer_llm = reviewer_llm if reviewer_llm is not None else llm
        self.retry_failed = retry_failed
        self._log_lock = threading.Lock()

    # ---- state helpers ----
    def say(self, msg: str) -> None:
        with self._log_lock:
            self.log(msg)

    def pkg_state(self, wp_id: str) -> dict:
        return self.p.state()["packages"].get(wp_id, {})

    def set_pkg(self, wp_id: str, **fields) -> None:
        def f(st):
            st["packages"].setdefault(wp_id, {}).update(fields)
        self.p.update_state(f)
        if "status" in fields:
            self.p.events.emit("package_status", unit_id=wp_id, **{k: v for k, v in fields.items()
                                                                   if isinstance(v, (str, int, float))})

    def init_packages(self) -> None:
        current = self.p.state()["packages"]
        for w in self.order.packages:
            st = current.get(w.id, {}).get("status")
            if st is None or st == "running" or (st == "failed" and self.retry_failed) or \
                    (st == "blocked" and self.retry_failed):
                self.set_pkg(w.id, status="pending", programs=w.programs, module=w.module, wave=w.wave,
                             lane=w.lane, lane_reason=w.lane_reason)

    # ---- the run ----
    def run(self) -> dict:
        if not self.p.state().get("scaffold"):
            commit = scaffold(self.p, self.repo, self.plan, self.order, self.overlay.notes.all())
            self.p.update_state(lambda st: st.update(scaffold=commit))
            self.say(f"[wave 0] scaffold committed on main ({commit[:8]}): AGENTS.md, conventions, "
                     f"{len(self.order.modules)} module packages")
        self.init_packages()
        workers = max(1, int(self.p.config["orchestrator"]["workers"]))
        for i, wave in enumerate(self.order.waves, 1):
            ready = []
            for wid in wave:
                st = self.pkg_state(wid).get("status")
                if st in TERMINAL:
                    continue
                w = self.order.package(wid)
                bad = [d for d in w.depends_on if self.pkg_state(d).get("status") != "merged"]
                if bad:
                    self.set_pkg(wid, status="blocked", reason=f"callee package(s) not merged: {', '.join(bad)}")
                    self.say(f"[wave {i}] {wid} blocked: {', '.join(bad)} not merged")
                    continue
                ready.append(w)
            if not ready:
                continue
            self.say(f"[wave {i}] {len(ready)} package(s) in parallel (workers={workers}): "
                     f"{', '.join(w.id for w in ready)}")
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(self.run_package, ready))
            counts = self.overlay.curate(self.facts)
            if any(counts.values()):
                self.say(f"[wave {i}] curator: {counts['accepted']} finding(s) accepted into the KB overlay "
                         f"(version {self.overlay.version()}), {counts['rejected']} rejected, "
                         f"{counts['for_human']} for a human")
                self.p.events.emit("kb_curated", wave=i, version=self.overlay.version(), **counts)
            self.module_gates()
        self.module_gates()
        return self.summary()

    def summary(self) -> dict:
        st = self.p.state()
        by: dict[str, list[str]] = {}
        for wid, s in st["packages"].items():
            by.setdefault(s.get("status", "?"), []).append(wid)
        return {"packages": {k: sorted(v) for k, v in sorted(by.items())},
                "modules": {m: s.get("status") for m, s in st.get("modules", {}).items()}}

    # ---- one package ----
    def run_package(self, w: WorkPackage) -> None:
        t0 = time.time()
        self.set_pkg(w.id, status="running", started=t0, reason="")
        self.say(f"[{w.id}] engineer started on {', '.join(w.programs)} -> {w.package}")
        try:
            tree = self.repo.add_worktree(w.id)
            ctx = WorkContext(self.p, self.facts, self.overlay, self.order, w, tree, self.gate,
                              Scratchpad(self.p.runs / "notes" / f"{w.id}.md"),
                              max_attempts=int(self.p.config["budgets"]["attempts_per_package"]))
            module = self.plan.module(w.module)

            def on_result(res: GateResult):
                first = next((f["message"][:160] for f in res.findings if f.get("severity") == "blocker"), "")
                self.say(f"[{w.id}] submit #{ctx.state['attempts']} -> {res.status.upper()} ({res.sid})"
                         + (f": {first}" if first and not res.green else ""))

            if w.lane == "tests":
                qa = self.run_qa(w, ctx, module)
                if qa is not None:
                    self.set_pkg(w.id, status="failed", reason=qa, seconds=round(time.time() - t0, 1))
                    self.say(f"[{w.id}] FAILED: {qa}")
                    return
            agent, message = engineer(self.llm, ctx, module.name, module.purpose, events=self.p.events,
                                      log=lambda *a: None, on_result=on_result)
            result = agent.run(message)
            evidence = self.evidence(w, ctx, result)
            if ctx.state["green"]:
                self.restore_green_snapshot(w, ctx, tree)
                self.write_evidence(tree, w, evidence)
                self.repo.commit_all(f"{w.id}: migrate {', '.join(w.programs)} (verified, "
                                     f"{ctx.state['attempts']} submission(s))", cwd=tree)
                if self.p.config["orchestrator"].get("reviewer") and self.reviewer_llm is not None:
                    evidence["review"] = self.run_review(ctx, w)
                    self.write_evidence(tree, w, evidence)
                    self.repo.commit_all(f"{w.id}: reviewer notes", cwd=tree)
                commit = self.repo.merge(w.id, f"merge {w.id} ({', '.join(w.programs)}): verifier green")
                self.set_pkg(w.id, status="merged", reason="", commit=commit, attempts=ctx.state["attempts"],
                             seconds=round(time.time() - t0, 1), tokens=evidence["usage"],
                             counterexamples_fixed=len(evidence["counterexamples"]))
                self.say(f"[{w.id}] merged into main ({commit[:8]}) after {ctx.state['attempts']} submission(s)")
            else:
                self.write_evidence(tree, w, evidence)
                self.repo.commit_all(f"{w.id}: work in progress (NOT verified: {result.stop_reason})", cwd=tree)
                self.set_pkg(w.id, status="failed", reason=f"{result.stop_reason} after {ctx.state['attempts']} "
                             f"submission(s)", attempts=ctx.state["attempts"], seconds=round(time.time() - t0, 1),
                             tokens=evidence["usage"])
                self.say(f"[{w.id}] FAILED: {result.stop_reason} after {ctx.state['attempts']} submission(s); "
                         f"branch wp/{w.id} kept for a human")
        except Exception as e:  # noqa: BLE001 - one package failing must not stop the run
            self.set_pkg(w.id, status="failed", reason=f"{type(e).__name__}: {e}",
                         trace=traceback.format_exc()[-2000:])
            self.say(f"[{w.id}] FAILED with {type(e).__name__}: {e}")
        finally:
            self.repo.remove_worktree(w.id)

    def run_qa(self, w: WorkPackage, ctx: WorkContext, module) -> str | None:
        """Tests lane, contract first: QA writes the Ports file and the tests before the engineer starts. They are
        committed and frozen (the engineer cannot edit them). Returns a failure reason, or None."""
        self.say(f"[{w.id}] tests lane ({w.lane_reason}): QA writing the contract and tests")
        reg = ToolRegistry(max_out=12000)
        register_qa_tools(reg, ctx)
        res = qa_author(self.llm, ctx, module.name, module.purpose, events=self.p.events, log=lambda *a: None)
        check = reg.call("check_tests", {})
        if not check.startswith("exit=0"):
            retry = (f"Your tests for {w.id} do not compile against the program's black-box API stub yet. Fix every "
                     f"error with write_qa_file, run check_tests until it passes, then finish.\n\n{check[:5000]}")
            res = qa_author(self.llm, ctx, module.name, module.purpose, events=self.p.events, log=lambda *a: None,
                            message=retry)
            check = reg.call("check_tests", {})
        ctx.state["qa"] = {"stop_reason": res.stop_reason, "summary": (res.output or {}).get("summary"),
                           "cases": (res.output or {}).get("cases"), "usage": res.usage,
                           "files": sorted(ctx.state.get("qa_files", set()))}
        if not check.startswith("exit=0"):
            return f"QA tests do not compile ({res.stop_reason}): {check[:300]}"
        ctx.state["frozen"] = set(ctx.state.get("qa_files", set()))
        self.repo.commit_all(f"{w.id}: QA contract and tests ({len(ctx.state['frozen'])} file(s))", cwd=ctx.tree)
        self.say(f"[{w.id}] QA committed {len(ctx.state['frozen'])} file(s): {(res.output or {}).get('summary', '')[:120]}")
        return None

    def restore_green_snapshot(self, w: WorkPackage, ctx: WorkContext, tree: Path) -> None:
        """Commit exactly what the verifier accepted (the agent may have written after its green submit)."""
        green = next(r for r in reversed(ctx.state["results"]) if r.green)
        snap = self.p.verify_dir / w.id / green.sid / "target" / w.path
        mine = tree / w.path
        classes = {cls: p for p, (path, cls) in self.gate.owners().items() if path == w.path}
        ours = lambda name: owner_of(name, classes) in w.programs  # noqa: E731
        for f in mine.glob("*.java"):
            if ours(f.name) and not (snap / f.name).exists():
                f.unlink()  # written after the green submission: not what the verifier accepted
        for f in snap.glob("*.java"):
            if ours(f.name):
                shutil.copy2(f, mine / f.name)

    def evidence(self, w: WorkPackage, ctx: WorkContext, result) -> dict:
        results = ctx.state["results"]
        cex = [c | {"sid": r.sid} for r in results if not r.green for c in r.counterexamples()]
        return {"package": w.id, "programs": w.programs, "module": w.module, "wave": w.wave,
                "lane": w.lane, "lane_reason": w.lane_reason, "qa": ctx.state.get("qa"),
                "kb_version": self.facts.version, "kb_overlay_version": self.overlay.version(),
                "llm": getattr(self.llm, "model", "?"), "stop_reason": result.stop_reason, "steps": result.steps,
                "usage": result.usage,
                "submissions": [{"sid": r.sid, "verdict": r.status, "summary": r.summary, "report": r.report}
                                for r in results],
                "counterexamples": cex,
                "test_failures": [{"sid": r.sid, "message": f["message"][:600]} for r in results if not r.green
                                  for f in r.findings if f.get("category") in ("test_failure", "build_error")
                                  and w.lane == "tests"][:20]}

    def write_evidence(self, tree: Path, w: WorkPackage, evidence: dict) -> None:
        d = tree / "verification"
        d.mkdir(exist_ok=True)
        (d / f"{w.id}.json").write_text(json.dumps(evidence, indent=2, default=str))

    def run_review(self, ctx: WorkContext, w: WorkPackage) -> dict:
        try:
            diff = self.repo.git("diff", "main...HEAD", cwd=ctx.tree)
            res = review(self.reviewer_llm, ctx, diff[:60000], events=self.p.events, log=lambda *a: None)
            out = res.output or {"verdict": "none", "summary": f"review did not finish ({res.stop_reason})"}
            self.say(f"[{w.id}] reviewer: {out.get('verdict')}: {str(out.get('summary', ''))[:140]}")
            return out
        except Exception as e:  # noqa: BLE001 - the reviewer is advisory
            return {"verdict": "none", "summary": f"review failed: {type(e).__name__}: {e}"}

    # ---- module gates ----
    def module_gates(self) -> None:
        if self.p.config["gate"].get("mode") == "build":
            return  # ablation without a verifier: nothing to re-verify (the scorer judges the result)
        st = self.p.state()
        for module_id, wps in self.order.modules.items():
            if st.get("modules", {}).get(module_id, {}).get("status"):
                continue
            statuses = [st["packages"].get(x, {}).get("status") for x in wps]
            if not all(s in TERMINAL for s in statuses):
                continue
            programs = [p for x in wps if st["packages"][x].get("status") == "merged"
                        and self.order.package(x).lane == "verified" for p in self.order.package(x).programs]
            if not programs:
                why = "no verified-lane package merged" if any(s == "merged" for s in statuses) else "nothing merged"
                self.p.update_state(lambda s, m=module_id, y=why: s.setdefault("modules", {}).update(
                    {m: {"status": y}}))
                continue
            tier = self.p.config["gate"].get("module_tier", "bounded")
            self.say(f"[module {module_id}] module gate: re-verifying {len(programs)} program(s) on main "
                     f"(tier {tier}) ...")
            res = self.gate.check(f"module-{module_id}", programs, self.repo.path, tier=tier)
            complete = all(s == "merged" for s in statuses)
            entry = {"status": res.status, "sid": res.sid, "summary": res.summary, "report": res.report,
                     "programs": programs, "complete": complete}
            self.p.update_state(lambda s, m=module_id, e=entry: s.setdefault("modules", {}).update({m: e}))
            self.say(f"[module {module_id}] module gate {res.status.upper()}"
                     + ("" if complete else " (partial: some packages were not merged)"))
