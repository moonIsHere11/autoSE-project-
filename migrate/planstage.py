"""Plan stage: the architecture plan (planner part 1: deterministic draft + optional agent review) and the
migration order (part 2: work packages, leaf-first waves). A human can accept the plan or replace it with an
architecture.json of their own, which must validate against the same invariants."""
from __future__ import annotations

import json
from pathlib import Path

from planner.architecture.config import PlannerConfig
from planner.architecture.draft import make_draft
from planner.architecture.plan import ArchitecturePlan
from planner.architecture.render import layout, render_markdown
from planner.architecture.review import review
from planner.architecture.validate import validate_plan
from planner.kb_phase0 import Phase0Kb
from planner.ordering import MigrationOrder, make_order, render_order

from .kbstage import KbFacts
from .project import Project


class PlanError(RuntimeError):
    pass


def _write_plan(p: Project, plan: ArchitecturePlan) -> None:
    p.plan_dir.mkdir(parents=True, exist_ok=True)
    (p.plan_dir / "architecture.json").write_text(json.dumps(plan.to_dict(), indent=1) + "\n")
    (p.plan_dir / "architecture.md").write_text(render_markdown(plan))


def _write_order(p: Project, plan: ArchitecturePlan, kb) -> MigrationOrder:
    facts = KbFacts(p.kb, p.source)
    cfg = PlannerConfig.from_dict(p.config["planner"].get("architecture"))
    order = make_order(plan, kb, scope=facts.scope(), target=p.target, root=cfg.root_package)
    (p.plan_dir / "order.json").write_text(json.dumps(order.to_dict(), indent=1) + "\n")
    (p.plan_dir / "order.md").write_text(render_order(order))
    return order


def make_plan(p: Project, llm=None, log=print) -> tuple[ArchitecturePlan, MigrationOrder]:
    kb = Phase0Kb(p.root)
    cfg = PlannerConfig.from_dict(p.config["planner"].get("architecture"))
    plan, g = make_draft(kb, cfg)
    log(f"[plan] draft: {len(plan.modules)} modules over {len(plan.program_ids())} programs, "
        f"{len(plan.open_questions)} open question(s)")
    if llm is not None:
        log("[plan] planner agent reviewing uncertain placements ...")
        plan = review(plan, g, kb, llm, cfg, target=p.target.capitalize(), events=p.events, log=lambda *a: None)
        log(f"[plan] review applied {len(plan.edits)} edit(s)")
    plan.layout = layout(plan, p.target, cfg.root_package)
    plan.inputs = {**plan.inputs, "target": p.target}
    problems = validate_plan(plan, kb)
    if problems:
        raise PlanError("plan failed validation: " + "; ".join(problems[:5]))
    _write_plan(p, plan)
    return plan, _write_order(p, plan, kb)


def use_uploaded_plan(p: Project, path: Path) -> tuple[ArchitecturePlan, MigrationOrder]:
    kb = Phase0Kb(p.root)
    plan = ArchitecturePlan.from_dict(json.loads(Path(path).read_text()))
    cfg = PlannerConfig.from_dict(p.config["planner"].get("architecture"))
    if not plan.layout:
        plan.layout = layout(plan, p.target, cfg.root_package)
    problems = validate_plan(plan, kb)
    if problems:
        raise PlanError("the uploaded architecture is invalid: " + "; ".join(problems[:8]))
    plan.inputs = {**plan.inputs, "source": f"uploaded: {path}"}
    _write_plan(p, plan)
    return plan, _write_order(p, plan, kb)


def summary(plan: ArchitecturePlan, order: MigrationOrder) -> str:
    L = ["", "Architecture plan:"]
    for m in plan.modules:
        L.append(f"  {m.name:<24} {m.kind:<9} {', '.join(a.program for a in m.programs)}")
    L.append("Migration order (callees first):")
    for i, wave in enumerate(order.waves, 1):
        L.append(f"  wave {i}: {', '.join(wave)}")
    tests = [w for w in order.packages if w.lane == "tests"]
    L.append(f"Lanes: {len(order.packages) - len(tests)} verified (against GnuCOBOL), {len(tests)} tests "
             f"(QA-written tests; the verifier cannot run them)")
    for w in tests:
        L.append(f"  tests lane: {w.id} ({w.lane_reason})")
    if plan.open_questions:
        L.append(f"Open questions for the reviewer: {len(plan.open_questions)} (see plan/architecture.md)")
    return "\n".join(L)
