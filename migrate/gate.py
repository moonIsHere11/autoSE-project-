"""The verifier gate. A submission is an immutable snapshot of a worktree; the COBOL view holds the package's
programs, their transitive callees and every copybook. The verifier runs out of process under its own venv
(migrate.gate_runner) and its verdict is the only thing that decides whether code may merge."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path

from harness.feedback import format_verdict
from harness.types import Verdict

from .kbstage import KbFacts
from .project import REPO, Project

TIERS = {"tested": "0,1", "bounded": "0,1,2", "proven": "0,1,2,3"}
SNAPSHOT_IGNORE = shutil.ignore_patterns(".git", "build", "*.class", "__pycache__")


@dataclass
class GateResult:
    status: str                       # green | red | error
    summary: str
    sid: str
    findings: list[dict] = field(default_factory=list)
    units: list[dict] = field(default_factory=list)
    report: str | None = None         # path of the verifier's report.json
    blockers: dict = field(default_factory=dict)

    @property
    def green(self) -> bool:
        return self.status == "green"

    def feedback(self) -> str:
        return format_verdict(self.sid, Verdict(self.status, self.summary, self.findings, self.units))

    def counterexamples(self) -> list[dict]:
        return [{"unit": f.get("unit_id"), "message": f["message"][:400], "counterexample": f["counterexample"]}
                for f in self.findings if f.get("counterexample")]


class Gate:
    def __init__(self, project: Project, facts: KbFacts, runner=None):
        self.project, self.facts = project, facts
        self.runner = runner or self._run_verifier
        self._lock = threading.Lock()

    # ---- inputs ----
    def closure(self, programs: list[str]) -> list[str]:
        known, seen, todo = set(self.facts.program_ids()), set(), list(programs)
        while todo:
            p = todo.pop()
            if p in seen or p not in known:
                continue
            seen.add(p)
            todo += self.facts.calls(p)
        return sorted(seen)

    def cobol_view(self, programs: list[str]) -> Path:
        """verify/_cobol/<key>/: the programs, their transitive callees, and every non-program source file."""
        progs = self.closure(programs)
        key = hashlib.sha256(",".join(progs).encode()).hexdigest()[:12]
        d = self.project.verify_dir / "_cobol" / key
        with self._lock:
            if d.exists():
                return d
            tmp = d.with_suffix(".tmp")
            shutil.rmtree(tmp, ignore_errors=True)
            src = self.project.source
            wanted = {self.facts.program_files()[p]["path"] for p in progs}
            program_paths = {f["path"] for f in self.facts.inventory if f.get("kind") == "program"}
            for p in src.rglob("*"):
                rel = p.relative_to(src).as_posix()
                if p.is_dir() or (rel in program_paths and rel not in wanted):
                    continue  # other programs stay out: the verifier front end would parse them all
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, tmp / rel)
            os.replace(tmp, d)
        return d

    def next_sid(self, wp: str) -> tuple[str, Path]:
        base = self.project.verify_dir / wp
        base.mkdir(parents=True, exist_ok=True)
        n = len([p for p in base.iterdir() if p.name.startswith("S-")]) + 1
        while True:
            sid = f"S-{n:04d}"
            try:
                (base / sid).mkdir()
                return sid, base / sid
            except FileExistsError:
                n += 1

    def previous_report(self, wp: str, before: str) -> Path | None:
        base = self.project.verify_dir / wp
        prev = None
        for p in sorted(base.glob("S-*/verifier/report.json")):
            if p.parent.parent.name < before:
                prev = p
        return prev

    # ---- check ----
    def check(self, wp: str, programs: list[str], tree: Path, tier: str | None = None) -> GateResult:
        tier = tier or self.project.config["gate"]["required_tier"]
        sid, sdir = self.next_sid(wp)
        target = sdir / "target"
        shutil.copytree(tree, target, ignore=SNAPSHOT_IGNORE)
        prev = self.previous_report(wp, sid)
        args = {"cobol": str(self.cobol_view(programs)), "target": str(target), "units": ",".join(programs),
                "tiers": TIERS[tier], "out": str(sdir), "sid": sid, "mode": self.project.config["verifier"]["mode"],
                "previous": str(prev) if prev else None,
                "config": self.project.config["verifier"].get("config")}
        (sdir / "request.json").write_text(json.dumps(args, indent=2))
        self.project.events.emit("gate_started", unit_id=wp, submission_id=sid, programs=programs, tier=tier)
        raw = self.runner(args)
        res = GateResult(raw.get("verdict", "error"), raw.get("summary", ""), sid, raw.get("findings", []),
                         raw.get("units", []), raw.get("report"), raw.get("blockers", {}))
        self.project.events.emit("gate_finished", unit_id=wp, submission_id=sid, verdict=res.status,
                                 summary=res.summary[:300])
        return res

    def _run_verifier(self, args: dict) -> dict:
        py = self.project.config["verifier"]["python"]
        cmd = [py, "-m", "migrate.gate_runner"] + [x for k, v in args.items() if v for x in (f"--{k}", str(v))]
        env = {**os.environ, "PYTHONPATH": str(REPO) + (os.pathsep + os.environ["PYTHONPATH"]
                                                          if os.environ.get("PYTHONPATH") else "")}
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, env=env, cwd=REPO)
        except subprocess.TimeoutExpired:
            return {"verdict": "error", "summary": "verifier timed out after 3600 s"}
        except OSError as e:
            return {"verdict": "error", "summary": f"cannot start the verifier ({py}): {e}"}
        lines = [ln for ln in r.stdout.strip().splitlines() if ln.startswith("{")]
        if not lines:
            return {"verdict": "error", "summary": f"verifier produced no result (exit {r.returncode}): "
                                                   f"{(r.stderr or r.stdout)[-1500:]}"}
        return json.loads(lines[-1])
