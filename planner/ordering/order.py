"""The migration order: which programs are migrated together and in what sequence.

- A work package is one program, or one strongly connected component of the CALL graph (programs that call
  each other are migrated and verified together).
- Waves are leaf-first: a package's wave is 1 + the highest wave of the packages it calls, so every package
  starts with its callees already migrated, verified and merged. Wave 0 is the scaffold (not a package).
- Out-of-scope programs (the caller passes `scope`: program -> reason) are `skipped`. Packages that call a
  skipped package, or a program outside the estate, are `blocked`, transitively: they could not be verified.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import networkx as nx

from ..architecture.plan import ArchitecturePlan
from ..architecture.render import layout
from ..kb import KnowledgeSource

SCHEMA_VERSION = "1.0"


@dataclass
class WorkPackage:
    id: str
    programs: list[str]
    module: str
    package: str                     # target-language package, e.g. app.accounts
    path: str                        # source directory in the migrated repo, e.g. src/main/java/app/accounts/
    depends_on: list[str] = field(default_factory=list)   # package ids (callees)
    wave: int = 0                    # 0 for skipped/blocked packages
    status: str = "planned"          # planned | skipped | blocked
    reason: str = ""


@dataclass
class MigrationOrder:
    schema_version: str = SCHEMA_VERSION
    kb_version: str = ""
    packages: list[WorkPackage] = field(default_factory=list)
    waves: list[list[str]] = field(default_factory=list)       # waves[i] = package ids of wave i+1
    modules: dict[str, list[str]] = field(default_factory=dict)  # module id -> package ids

    def package(self, wp_id: str) -> WorkPackage:
        for w in self.packages:
            if w.id == wp_id:
                return w
        raise KeyError(f"no work package {wp_id!r}")

    def package_of(self, program: str) -> WorkPackage:
        for w in self.packages:
            if program in w.programs:
                return w
        raise KeyError(f"program {program!r} is in no work package")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> MigrationOrder:
        return cls(schema_version=d["schema_version"], kb_version=d.get("kb_version", ""),
                   packages=[WorkPackage(**w) for w in d["packages"]], waves=[list(w) for w in d["waves"]],
                   modules={k: list(v) for k, v in d["modules"].items()})


def _package(path: str) -> str:
    """src/main/java/app/accounts/ -> app.accounts (python: app/accounts/ -> app.accounts)."""
    parts = [p for p in path.strip("/").split("/") if p]
    if parts[:3] == ["src", "main", "java"]:
        parts = parts[3:]
    return ".".join(parts)


def make_order(plan: ArchitecturePlan, kb: KnowledgeSource, scope: dict[str, str] | None = None, *,
               target: str = "java", root: str = "app") -> MigrationOrder:
    scope = {k: v for k, v in (scope or {}).items() if v}
    paths = plan.layout or layout(plan, target, root)
    in_plan = set(plan.program_ids())
    calls = {p.id: sorted(set(p.calls)) for p in kb.programs() if p.id in in_plan}
    g = nx.DiGraph()
    g.add_nodes_from(sorted(in_plan))
    for src, dsts in calls.items():
        for d in dsts:
            if d in in_plan and d != src:
                g.add_edge(src, d)
    cond = nx.condensation(g)  # deterministic for a given node order; members are sets
    comp_programs = {c: sorted(cond.nodes[c]["members"]) for c in cond.nodes}
    ids = {c: "WP-" + "+".join(ps) for c, ps in comp_programs.items()}

    packages: dict[int, WorkPackage] = {}
    for c, ps in comp_programs.items():
        module = plan.module_of(ps[0])
        path = paths.get(module.id, "")
        packages[c] = WorkPackage(ids[c], ps, module.id, _package(path), path,
                                  depends_on=sorted(ids[d] for d in cond.successors(c)))

    # leaf-first: process callees before callers (reverse topological order of caller -> callee edges)
    for c in reversed(list(nx.lexicographical_topological_sort(cond, key=lambda n: ids[n]))):
        w = packages[c]
        skipped = [p for p in w.programs if p in scope]
        external = sorted({d for p in w.programs for d in calls.get(p, []) if d not in in_plan})
        bad_deps = [packages[d] for d in cond.successors(c) if packages[d].status != "planned"]
        if skipped:
            w.status, w.reason = "skipped", "; ".join(f"{p}: {scope[p]}" if len(w.programs) > 1 else scope[p]
                                                       for p in skipped)
        elif external:
            w.status, w.reason = "blocked", f"calls {', '.join(external)}, which is not in the estate"
        elif bad_deps:
            w.status = "blocked"
            w.reason = "calls " + ", ".join(f"{d.id} ({d.status})" for d in sorted(bad_deps, key=lambda x: x.id))
        else:
            w.wave = 1 + max((packages[d].wave for d in cond.successors(c)), default=0)

    ordered = sorted(packages.values(), key=lambda w: (w.wave == 0, w.wave, w.module, w.id))
    waves: list[list[str]] = []
    for w in ordered:
        if w.status == "planned":
            while len(waves) < w.wave:
                waves.append([])
            waves[w.wave - 1].append(w.id)
    modules: dict[str, list[str]] = {}
    for w in ordered:
        modules.setdefault(w.module, []).append(w.id)
    return MigrationOrder(kb_version=kb.kb_version(), packages=ordered, waves=waves,
                          modules={k: sorted(v) for k, v in sorted(modules.items())})


def render_order(order: MigrationOrder) -> str:
    L = ["# Migration order", "",
         f"KB {order.kb_version}. {len(order.packages)} work packages in {len(order.waves)} waves "
         f"(wave 0 is the scaffold). Callees are always migrated, verified and merged before their callers.", ""]
    for i, wave in enumerate(order.waves, 1):
        L += [f"## Wave {i}", "", "| package | programs | module | Java package | needs |", "| --- | --- | --- | --- | --- |"]
        for wid in wave:
            w = order.package(wid)
            L.append(f"| {w.id} | {', '.join(w.programs)} | {w.module} | `{w.package}` | {', '.join(w.depends_on) or '-'} |")
        L.append("")
    rest = [w for w in order.packages if w.status != "planned"]
    if rest:
        L += ["## Not migrated", "", "| package | status | reason |", "| --- | --- | --- |"]
        L += [f"| {w.id} | {w.status} | {w.reason} |" for w in rest]
    return "\n".join(L) + "\n"
