"""Coverage stats for one run, the same way for every arm: how many COBOL programs have a Java class in the final tree.

    python3 test/stats.py RUN_DIR OUT.json [--build]

RUN_DIR has `source/` (COBOL) and `migrated/` (Java). Harness runs: the checked-out tree is branch `main`, i.e.
verified/QA-passed code only. With --build, `migrated/build.sh` is run (the Claude Code arm's JDK 17 build) and its
success recorded. This is deliberately weak evidence: it says nothing about correctness. It exists so tests-lane
datasets (where `migrate score` has nothing to verify) still have a number for every arm.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from migrate.gate import pascal  # noqa: E402

COBOL_EXT = {".cbl", ".cob", ".cobol"}


def program_ids(source: Path) -> list[str]:
    ids = []
    for f in sorted(source.rglob("*")):
        if f.suffix.lower() in COBOL_EXT and f.is_file():
            text = f.read_text(errors="replace")
            if re.search(r"PROCEDURE\s+DIVISION", text, re.I):
                m = re.search(r"PROGRAM-ID\.?\s+['\"]?([A-Za-z0-9-]+)", text, re.I)
                ids.append((m.group(1) if m else f.stem).upper())
    return ids


def main() -> int:
    run, out = Path(sys.argv[1]), Path(sys.argv[2])
    ids = program_ids(run / "source")
    tree = run / "migrated"
    classes = {p.stem for p in tree.rglob("*.java")
               if "src/main/java" in p.as_posix() and "/build/" not in p.as_posix()}
    missing = sorted(i for i in ids if pascal(i) not in classes)
    builds = None
    if "--build" in sys.argv and (tree / "build.sh").exists():
        r = subprocess.run(["sh", str(tree / "build.sh")], capture_output=True, text=True, timeout=900)
        builds = r.returncode == 0 and bool(classes)  # an empty tree does not "build"
    out.write_text(json.dumps({"programs": len(ids), "with_class": len(ids) - len(missing), "missing": missing,
                               "builds": builds}, indent=1))
    print(f"{len(ids) - len(missing)}/{len(ids)} programs have a Java class" + ("" if builds is None else f"; builds: {builds}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
