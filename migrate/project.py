"""The run directory (OUT) and its persistent state.

OUT/ config.yaml  state.json  REPORT.md  ledger.json
     source/        copy of the input estate (agents read it, never write it)
     kb/            Phase 0 KB; kb/overlay/ holds user notes, agent findings and curated (learned) facts
     plan/          architecture.{json,md}, order.{json,md}
     migrated/      git repo; main holds verified code only
     worktrees/     one git worktree per running work package
     verify/        gate inputs and verifier outputs per submission, and module gates
     runs/          events.jsonl, agent notes
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import threading
from pathlib import Path

import yaml

from harness.events import EventLog

REPO = Path(__file__).resolve().parents[1]
STAGES = ("init", "notes", "kb", "plan", "migrate", "report")
DEFAULTS = {
    "target": {"language": "java", "version": "17"},   # the verifier image compiles with JDK 17
    "gate": {"required_tier": "bounded", "module_tier": "bounded",
             "mode": "verifier"},   # ablation: "build" = the in-run gate only compiles (score afterwards)
    "budgets": {"attempts_per_package": 5, "steps_per_package": 60, "check_retries_on_error": 2},
    "orchestrator": {"workers": 2, "reviewer": True},
    # engineer context: sized for large-context models; `--compact` shrinks it for small token-per-minute limits
    "engineer": {"context_budget": 60000, "keep_last": None, "inline_source_lines": 260, "packet_budget": 5000,
                 "max_prompt_chars": None, "kb_facts_chars": None, "deny_tools": [],
                 "use_kb": True},   # ablation: False = no KB facts, notes or KB tools for engineers
    "harness": {"llm": {"adapter": "groq", "model": "openai/gpt-oss-120b"}},
    "planner": {"architecture": {}},
    "verifier": {"python": str(Path.home() / ".venvs" / "cobol-verifier" / "bin" / "python"), "mode": "fast",
                 "config": str(Path(__file__).resolve().parent / "verifier.toml")},
}
IGNORE = shutil.ignore_patterns(".git", "__pycache__", "*.class", "kb", "plan", "migrated", "worktrees", "verify")


def merged(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = merged(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class Project:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        if not (self.root / "config.yaml").exists():
            raise FileNotFoundError(f"{self.root} is not a migration run directory (no config.yaml)")
        self.config = merged(DEFAULTS, yaml.safe_load((self.root / "config.yaml").read_text()) or {})
        self._lock = threading.RLock()
        self.events = EventLog(self.runs / "events.jsonl", self.config.get("run", {}).get("id", "R-001"),
                               module="migrate")

    # ---- layout ----
    source = property(lambda self: self.root / "source")
    kb = property(lambda self: self.root / "kb")
    overlay = property(lambda self: self.root / "kb" / "overlay")
    plan_dir = property(lambda self: self.root / "plan")
    migrated = property(lambda self: self.root / "migrated")
    worktrees = property(lambda self: self.root / "worktrees")
    verify_dir = property(lambda self: self.root / "verify")
    runs = property(lambda self: self.root / "runs")

    @property
    def target(self) -> str:
        return self.config["target"]["language"]

    # ---- creation ----
    @classmethod
    def create(cls, input_dir: Path, out: Path, overrides: dict | None = None) -> Project:
        input_dir, out = Path(input_dir).resolve(), Path(out).resolve()
        if not input_dir.is_dir():
            raise FileNotFoundError(f"input directory {input_dir} does not exist")
        if out == input_dir or out.is_relative_to(input_dir):
            raise ValueError("the output directory must be outside the input directory")
        if out.exists() and any(out.iterdir()):
            raise FileExistsError(f"{out} exists and is not empty (use `migrate resume {out}`)")
        out.mkdir(parents=True, exist_ok=True)
        shutil.copytree(input_dir, out / "source", ignore=IGNORE)
        cfg = merged({"run": {"id": "R-001", "input": str(input_dir)}, "source": {"dir": "source"}}, overrides or {})
        (out / "config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
        p = cls(out)
        p.set_stage("init")
        return p

    # ---- state (state.json, written atomically under a lock) ----
    @property
    def state_path(self) -> Path:
        return self.root / "state.json"

    def state(self) -> dict:
        with self._lock:
            if not self.state_path.exists():
                return {"stage": None, "done": [], "packages": {}, "modules": {}}
            return json.loads(self.state_path.read_text())

    def update_state(self, fn) -> dict:
        """fn(state) mutates the state; the result is written atomically."""
        with self._lock:
            st = self.state()
            fn(st)
            tmp = self.state_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(st, indent=2, sort_keys=True))
            os.replace(tmp, self.state_path)
            return st

    def set_stage(self, stage: str, done: bool = True) -> None:
        def f(st):
            st["stage"] = stage
            if done and stage not in st["done"]:
                st["done"].append(stage)
        self.update_state(f)
        self.events.emit("stage_done" if done else "stage_started", stage=stage)

    def done(self, stage: str) -> bool:
        return stage in self.state().get("done", [])
