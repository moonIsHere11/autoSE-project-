"""bin/migrate: one command from a directory of COBOL to a verified Java repository.

    migrate run INPUT [--out OUT] [--llm SPEC] [--workers N] [--tier tested|bounded|proven]
                      [--notes-file F | --no-notes] [--plan FILE] [--yes] [--no-plan-agent] [--no-reviewer]
    migrate resume OUT [--llm SPEC] [--retry-failed] [--yes]
    migrate status OUT
    migrate report OUT

Stages: init (copy INPUT to OUT/source) -> notes (your notes go into the KB) -> kb (Phase 0) -> plan
(architecture + order; you accept it or supply your own architecture.json) -> migrate (orchestrated agents,
verifier gate, merges) -> report (OUT/REPORT.md, OUT/ledger.json). Exit codes: 0 done, 1 finished with packages
not merged, 2 bad input, 3 internal error."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from harness.llm import LLMError

from . import ledger as ledger_mod
from .kbstage import KbError, KbFacts, Overlay, build_kb
from .llms import make_llm
from .notes import collect_interactive, parse_file
from .orchestrator import Orchestrator
from .planstage import PlanError, make_plan, summary, use_uploaded_plan
from .project import Project


class BadInput(Exception):
    pass


def say(msg: str = "") -> None:
    print(msg, flush=True)


def _llm_spec(p: Project, args) -> object:
    return args.llm or p.config["harness"]["llm"]


def _make_llm(spec):
    try:
        return make_llm(spec)
    except LLMError as e:
        raise BadInput(f"cannot create the LLM ({spec}): {e}. Set the API key, pick another adapter with --llm "
                       f"(groq:<model>, openai:<model>, anthropic:<model>), or run the demo with "
                       f"--llm replay:demo/replay") from e


def interactive(args) -> bool:
    return sys.stdin.isatty() and not args.yes


def stage_notes(p: Project, args) -> None:
    overlay = Overlay(p.root / "kb_overlay")
    texts: list[str] = []
    if getattr(args, "notes_file", None):
        texts = parse_file(Path(args.notes_file))
    elif not getattr(args, "no_notes", False) and interactive(args):
        texts = collect_interactive()
    if texts:
        overlay.notes.add(texts)
    say(f"[notes] {len(texts)} note(s) recorded in the KB overlay")
    p.set_stage("notes")


def stage_kb(p: Project) -> None:
    t0 = time.time()
    build_kb(p, log=say)
    facts = KbFacts(p.kb, p.source)
    Overlay(p.root / "kb_overlay", facts.version).notes.link(facts.program_ids())
    scope = facts.scope()
    say(f"[kb] {len(facts.program_ids())} programs, {len(facts.copybook_files())} copybooks, KB {facts.version[:12]} "
        f"({time.time() - t0:.0f}s)" + (f"; out of scope: {', '.join(f'{k} ({v})' for k, v in scope.items())}"
                                         if scope else ""))
    p.set_stage("kb")


def stage_plan(p: Project, args) -> None:
    llm = None
    spec = _llm_spec(p, args)
    if not args.no_plan_agent and not str(spec).startswith("replay") and not (isinstance(spec, dict)
                                                                              and spec.get("adapter") == "replay"):
        try:
            llm = make_llm(spec)
        except LLMError as e:
            say(f"[plan] no LLM for the planner agent ({e}); using the deterministic draft")
    if args.plan:
        plan, order = use_uploaded_plan(p, Path(args.plan))
    else:
        plan, order = make_plan(p, llm, log=say)
    say(summary(plan, order))
    if interactive(args):
        while True:
            ans = input("\nAccept this plan? [Y]es / [n]o (stop) / path to your own architecture.json: ").strip()
            if ans.lower() in ("", "y", "yes"):
                break
            if ans.lower() in ("n", "no"):
                raise BadInput("plan rejected; edit plan/architecture.json or pass --plan FILE, then `migrate resume`")
            try:
                plan, order = use_uploaded_plan(p, Path(ans).expanduser())
                say(summary(plan, order))
            except (OSError, ValueError, KeyError, PlanError) as e:
                say(f"cannot use {ans}: {e}")
    say(f"[plan] written to {p.plan_dir}/ (architecture.md, order.md)")
    p.set_stage("plan")


def stage_migrate(p: Project, args) -> dict:
    llm = _make_llm(_llm_spec(p, args))
    say(f"[migrate] engineers: {getattr(llm, 'model', '?')}; gate tier: {p.config['gate']['required_tier']}; "
        f"workers: {p.config['orchestrator']['workers']}")
    orch = Orchestrator(p, llm, log=say, retry_failed=getattr(args, "retry_failed", False))
    result = orch.run()
    p.set_stage("migrate")
    return result


def stage_report(p: Project) -> Path:
    out = ledger_mod.write_report(p)
    p.set_stage("report")
    return out


def pipeline(p: Project, args) -> int:
    if not p.done("notes"):
        stage_notes(p, args)
    if not p.done("kb"):
        stage_kb(p)
    if not p.done("plan"):
        stage_plan(p, args)
    result = stage_migrate(p, args)
    report = stage_report(p)
    say("")
    say(json.dumps(result, indent=1))
    say(f"\nReport: {report}\nMigrated repo (main = verified code only): {p.migrated}")
    statuses = result["packages"]
    return 0 if not any(k in statuses for k in ("failed", "blocked")) else 1


def overrides(args) -> dict:
    o: dict = {}
    if args.llm:
        adapter, _, model = args.llm.partition(":")
        o.setdefault("harness", {})["llm"] = {"adapter": adapter, **({"model": model} if model else {})}
    if args.workers:
        o.setdefault("orchestrator", {})["workers"] = args.workers
    if args.no_reviewer:
        o.setdefault("orchestrator", {})["reviewer"] = False
    if args.tier:
        o.setdefault("gate", {})["required_tier"] = args.tier
    if args.attempts:
        o.setdefault("budgets", {})["attempts_per_package"] = args.attempts
    if args.target:
        o.setdefault("target", {})["language"] = args.target
    return o


def cmd_run(args) -> int:
    inp = Path(args.input).resolve()
    out = Path(args.out).resolve() if args.out else inp.parent / f"{inp.name}-migrated"
    if args.target and args.target != "java":
        raise BadInput("only the java target has a verifier gate in this prototype")
    p = Project.create(inp, out, overrides(args))
    say(f"[init] {inp} -> {out}/source")
    return pipeline(p, args)


def cmd_resume(args) -> int:
    p = Project(Path(args.out))
    if args.llm:
        adapter, _, model = args.llm.partition(":")
        p.config["harness"]["llm"] = {"adapter": adapter, **({"model": model} if model else {})}
    return pipeline(p, args)


def cmd_status(args) -> int:
    p = Project(Path(args.out))
    st = p.state()
    say(f"stages done: {', '.join(st.get('done', []))}")
    for wid, s in sorted(st.get("packages", {}).items(), key=lambda kv: (kv[1].get("wave") or 99, kv[0])):
        say(f"  {wid:<28} {s.get('status', '?'):<9} {s.get('reason', '') or s.get('commit', '')[:8]}")
    for m, s in st.get("modules", {}).items():
        say(f"  module {m:<21} gate {s.get('status')}")
    return 0


def cmd_report(args) -> int:
    say(str(stage_report(Project(Path(args.out)))))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="migrate", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="migrate a directory of COBOL into a new run directory")
    r.add_argument("input")
    r.add_argument("--out", help="run directory to create (default: <input>-migrated next to the input)")
    r.add_argument("--target", help="java (default)")
    for x in (r,):
        x.add_argument("--notes-file", help="team notes, one per line (otherwise asked interactively)")
        x.add_argument("--no-notes", action="store_true")
        x.add_argument("--plan", help="use this architecture.json instead of the planner's")
        x.add_argument("--no-plan-agent", action="store_true", help="deterministic plan only")
        x.add_argument("--no-reviewer", action="store_true")
        x.add_argument("--workers", type=int)
        x.add_argument("--tier", choices=["tested", "bounded", "proven"])
        x.add_argument("--attempts", type=int, help="verifier submissions per work package (default 5)")
    for x in (r, sub.add_parser("resume", help="continue a run")):
        x.add_argument("--llm", help="groq:<model> | openai:<model> | anthropic:<model> | replay:<dir>")
        x.add_argument("--yes", action="store_true", help="no questions: accept the plan, no interactive notes")
        if x is not r:
            x.add_argument("out")
            x.add_argument("--retry-failed", action="store_true")
            x.set_defaults(no_plan_agent=False, plan=None, notes_file=None, no_notes=True)
    sub.add_parser("status").add_argument("out")
    sub.add_parser("report").add_argument("out")
    args = ap.parse_args(argv)
    try:
        return {"run": cmd_run, "resume": cmd_resume, "status": cmd_status, "report": cmd_report}[args.cmd](args)
    except (BadInput, FileNotFoundError, FileExistsError, KbError, PlanError, ValueError) as e:
        say(f"error: {e}")
        return 2
    except KeyboardInterrupt:
        say("\ninterrupted; continue with `migrate resume <out>`")
        return 3
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        say(f"internal error: {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
