"""End-to-end check of the module chain for one corpus program in any target language (java/python/go).

    python -m tools.chain_demo PROGRAM LANG [--bug-sed OLD NEW]

Builds a workspace (out/wsl_<prog>_<lang>), runs `phase0 build`, stages the corpus translation plus Phase 0's
driver template, submits, runs the Phase 2 adapter (`adapters/verifiers/nan/bin/phase2 check`) and prints
the verdict and the first findings. `--bug-sed` plants a one-off textual bug first.
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from harness.workspace import Workspace  # noqa: E402

prog, lang = sys.argv[1], sys.argv[2]
bug = sys.argv[sys.argv.index("--bug-sed") + 1: sys.argv.index("--bug-sed") + 3] if "--bug-sed" in sys.argv else None
ws_dir = REPO / "out" / f"wsl_{prog}_{lang}{'_bug' if bug else ''}"
if ws_dir.exists():
    shutil.rmtree(ws_dir)
(ws_dir / "source").mkdir(parents=True)
src = REPO / "corpus" / prog
cbl = next((src / "cobol").glob("*.cbl"))
shutil.copy(cbl, ws_dir / "source" / cbl.name)
(ws_dir / "config.yaml").write_text(json.dumps({
    "run": {"id": "R-001"}, "source": {"dir": "source", "dialect": "default"},
    "target": {"language": lang, "version": "1"},
    "gate": {"required_tier": "tested"}, "budgets": {"attempts_per_unit": 5, "check_retries_on_error": 1},
    "harness": {"verifier": {"adapter": "adapters.verifiers.nan:NanVerifier"}}}, indent=1))
r = subprocess.run([str(REPO / "phase0" / "bin" / "phase0"), "build", "--workspace", str(ws_dir)],
                   capture_output=True, text=True)
print("phase0 build rc", r.returncode, (r.stdout or r.stderr)[-300:].strip())
ws = Workspace(ws_dir)
shutil.copytree(src / lang, ws.staging, dirs_exist_ok=True)
tmpl = ws_dir / "kb" / "target" / "driver_template"
if tmpl.is_dir():
    shutil.copytree(tmpl, ws.staging, dirs_exist_ok=True)
    print("driver template:", sorted(p.relative_to(tmpl).as_posix() for p in tmpl.rglob("*") if p.is_file()))
if bug:
    hits = 0
    for f in ws.staging.rglob("*"):
        if f.is_file() and f.suffix in (".py", ".go", ".java") and bug[0] in f.read_text():
            f.write_text(f.read_text().replace(bug[0], bug[1], 1))
            hits += 1
            break
    print("bug planted:", hits)
sid = ws.submit([prog.upper()], [], 1, "chain")
t0 = time.time()
r = subprocess.run([str(REPO / "adapters" / "verifiers" / "nan" / "bin" / "phase2"), "check", "--workspace",
                    str(ws_dir), "--submission", sid], capture_output=True, text=True)
print(f"phase2 check rc {r.returncode} ({time.time() - t0:.0f} s):", (r.stdout or r.stderr)[-400:].strip())
rep = json.loads((ws_dir / "reports" / sid / "report.json").read_text())
print("verdict:", rep["verdict"], "|", rep.get("summary", "")[:160])
for f in rep.get("findings", [])[:4]:
    print("  finding", f.get("severity"), f.get("category"), (f.get("message") or "")[:200], "kb_refs=", f.get("kb_refs"))
