"""User notes: things the team knows that the code does not say. They go straight into the KB overlay
(`kb_overlay/notes.json`) and into every brief whose programs they mention (notes that name no program reach
every brief)."""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path
from typing import Callable

PROMPT = """
Before the KB is built: enter any important notes for the migration -- business rules, conventions,
things the code does not say (e.g. "FEECALC: tier G is waived for accounts under 1 year").
They go straight into the knowledge base and reach the agents working on the programs they mention.
One note per line; an empty line finishes.
"""


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def collect_interactive(ask: Callable[[str], str] = input, say: Callable[[str], None] = print) -> list[str]:
    say(PROMPT)
    out = []
    while True:
        try:
            line = ask(f"note {len(out) + 1}> ").strip()
        except EOFError:
            break
        if not line:
            break
        out.append(line)
    return out


def parse_file(path: Path) -> list[str]:
    """One note per non-empty line; lines starting with '#' are comments; a leading '- ' is dropped."""
    out = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line[2:].strip() if line.startswith("- ") else line)
    return out


class Notes:
    def __init__(self, path: Path):
        self.path = Path(path)

    def all(self) -> list[dict]:
        return json.loads(self.path.read_text()) if self.path.exists() else []

    def add(self, texts: list[str], source: str = "user") -> list[dict]:
        notes = self.all()
        for t in texts:
            notes.append({"id": f"N-{len(notes) + 1:03d}", "text": t, "source": source, "added": now(), "programs": []})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(notes, indent=2))
        return notes

    def link(self, program_ids: list[str]) -> None:
        """Record which programs each note mentions (word match on PROGRAM-IDs)."""
        notes = self.all()
        for n in notes:
            n["programs"] = sorted(p for p in program_ids if re.search(rf"(?<![A-Z0-9-]){re.escape(p)}(?![A-Z0-9-])",
                                                                        n["text"].upper()))
        if notes:
            self.path.write_text(json.dumps(notes, indent=2))

    def for_programs(self, programs: list[str]) -> list[dict]:
        return [n for n in self.all() if not n["programs"] or set(n["programs"]) & set(programs)]
