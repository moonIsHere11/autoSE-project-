"""Wave 0: the scaffold every work package starts from. Deterministic, committed once on main.

AGENTS.md is a map (layout, frozen conventions, module list, where the KB and plan are, team notes), not an
encyclopedia: details live in the KB and the plan."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from planner.architecture.plan import ArchitecturePlan
from planner.ordering import MigrationOrder

from . import conventions
from .gitops import Repo
from .project import REPO, Project

COBOLRT = REPO / "runtimes" / "build" / "java" / "cobolrt.jar"

BUILD_SH = """#!/bin/sh
# Compile the migrated code. COBOLRT overrides the runtime jar location.
set -e
cd "$(dirname "$0")"
CP="${COBOLRT:-__COBOLRT__}"
rm -rf build/classes && mkdir -p build/classes
FILES=$(find src/main/java -name '*.java' 2>/dev/null)
[ -z "$FILES" ] && { echo "no Java sources yet"; exit 0; }
javac -nowarn -encoding ISO-8859-1 -cp "$CP" -d build/classes $FILES
echo "build ok"
"""


def agents_md(plan: ArchitecturePlan, order: MigrationOrder, notes: list[dict]) -> str:
    L = ["# AGENTS.md: map of the migrated repository", "",
         "This repository is the Java migration of a COBOL estate, produced by agents and admitted to `main` only",
         "through an independent verifier (GnuCOBOL differential testing + bounded model checking).", "",
         "## Layout", "", conventions.LAYOUT, "", "## Modules", "",
         "| module | package | purpose | work packages |", "| --- | --- | --- | --- |"]
    for m in plan.modules:
        wps = order.modules.get(m.id, [])
        pkg = next((order.package(w).package for w in wps), "")
        L.append(f"| {m.name} (`{m.id}`) | `{pkg}` | {m.purpose or '-'} | {', '.join(wps) or '-'} |")
    tests = [w for w in order.packages if getattr(w, "lane", "verified") == "tests"]
    L += ["", "## Two lanes", "",
          f"- verified lane ({len(order.packages) - len(tests)} packages): judged by the independent verifier "
          "against the real COBOL (GnuCOBOL), with proofs where the tools reach.",
          f"- tests lane ({len(tests)} packages): the verifier cannot run these programs (SQL, CICS, VSAM, ...); "
          "QA writes contract-first tests and the code must pass them." + (
              " Packages: " + ", ".join(f"{w.id} ({w.lane_reason})" for w in tests) if tests else ""),
          "", "## Frozen conventions", "", conventions.JAVA, "", conventions.CALL, "", conventions.PORTS, "",
          "## Where things are", "",
          "- KB (facts about the COBOL): `../kb/` (Phase 0) and `../kb_overlay/` (team notes, curated agent findings).",
          "- Plan: `../plan/architecture.md`, `../plan/order.md`.",
          "- COBOL source (read-only): `../source/`.", ""]
    if notes:
        L += ["## Team notes", ""] + [f"- {n['id']}: {n['text']}" for n in notes] + [""]
    return "\n".join(L)


def scaffold(project: Project, repo: Repo, plan: ArchitecturePlan, order: MigrationOrder, notes: list[dict]) -> str:
    repo.init()
    root = repo.path
    (root / "AGENTS.md").write_text(agents_md(plan, order, notes))
    (root / "build.sh").write_text(BUILD_SH.replace("__COBOLRT__", str(COBOLRT)))
    (root / "build.sh").chmod(0o755)
    (root / ".gitignore").write_text("build/\n*.class\n")
    kit = root / "src" / "test" / "java" / "testkit"
    kit.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(__file__).parent / "templates" / "Check.java", kit / "Check.java")
    (root / "verification").mkdir(exist_ok=True)
    (root / "verification" / "README.md").write_text(
        "Evidence for every merged work package: `<WP>.json` (verifier verdicts per paragraph, counterexamples "
        "found and fixed, reviewer comments).\n")
    docs = root / "docs"
    docs.mkdir(exist_ok=True)
    for name in ("architecture.md", "order.md"):
        if (project.plan_dir / name).exists():
            shutil.copy(project.plan_dir / name, docs / name)
    by_module = {m.id: m for m in plan.modules}
    for module_id, wps in order.modules.items():
        w = order.package(wps[0])
        if not w.path:
            continue
        d = root / w.path
        d.mkdir(parents=True, exist_ok=True)
        m = by_module.get(module_id)
        purpose = (m.purpose if m and m.purpose else (m.name if m else module_id)).replace("*/", "")
        progs = ", ".join(p for x in wps for p in order.package(x).programs)
        (d / "package-info.java").write_text(f"/**\n * Module {m.name if m else module_id} ({module_id}): {purpose}\n"
                                             f" * COBOL programs: {progs}.\n */\npackage {w.package};\n")
    (root / "verification" / "plan.json").write_text(json.dumps({"kb_version": order.kb_version,
                                                                 "waves": order.waves}, indent=2))
    return repo.commit_all("wave 0: scaffold (AGENTS.md, conventions, module packages, build script)") or repo.head()
