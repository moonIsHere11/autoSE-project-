# migrate: COBOL directory -> verified Java repository

One command runs the whole pipeline: knowledge base, architecture plan, migration order, a team of agents writing
Java in isolated git worktrees, and an independent verifier that decides what may merge.

## How to call me
```
bin/migrate run INPUT [--out OUT]                      # OUT defaults to <INPUT>-migrated next to INPUT
                [--llm groq:<model> | openai:<model> | anthropic:<model> | replay:<dir>]
                [--workers 2] [--tier tested|bounded|proven] [--attempts 5]
                [--notes-file notes.txt | --no-notes] [--plan my-architecture.json]
                [--yes] [--no-plan-agent] [--no-reviewer]
bin/migrate resume OUT [--llm ...] [--retry-failed]    # continue after a stop; merged packages are kept
bin/migrate status OUT                                 # per-package status
bin/migrate report OUT                                 # rebuild OUT/REPORT.md and OUT/ledger.json
python3 -m unittest discover -s tests/migrate -t .     # tests (git + javac; no Docker, no LLM)
```
Prerequisites (same as the verifier): Docker image `cobol-verifier-toolchain:0.1.0` (`make image`), venv
`~/.venvs/cobol-verifier` (`make venv`), `runtimes/build/java/cobolrt.jar` (`make runtimes`), `javac` and `git`.
LLM keys: `GROQ_API_KEY`, or `OPENAI_API_KEY` (+ `OPENAI_BASE_URL` for OpenRouter/Ollama/vLLM), or
`ANTHROPIC_API_KEY` (needs `pip install anthropic`). `--llm replay:demo/replay` needs no key (see Demo).

Exit codes: 0 everything merged, 1 finished with packages not merged, 2 bad input, 3 internal error.

## What happens
| stage | what | output |
| --- | --- | --- |
| init | copy INPUT to `OUT/source` (agents read it, never write it) | `OUT/config.yaml` |
| notes | you type notes (business rules, conventions the code doesn't show); they go straight into the KB | `OUT/kb_overlay/notes.json` |
| kb | Phase 0 builds the facts; the scope check marks what can't be verified (EXEC SQL/CICS, indexed files, SORT, strict-parse failures) | `OUT/kb/` |
| plan | architecture planner (draft + optional agent review), then the migration order; you accept it or give your own `architecture.json` (validated) | `OUT/plan/architecture.md`, `order.md` |
| migrate | wave 0 scaffold, then leaf-first waves of work packages, run in parallel | `OUT/migrated/` (git, `main` = verified code only) |
| report | verification ledger and report | `OUT/REPORT.md`, `OUT/ledger.json` |

### The team
| role | who | does |
| --- | --- | --- |
| architect | planner (`planner/architecture`) | modules, packages, data-store ownership |
| tech lead | `orchestrator.py`, deterministic | waves, worktrees, retries, merges, module gates; no LLM in control flow |
| engineer | one harness `Agent` per work package | reads the brief + KB + COBOL, writes its package, builds, submits, repairs from counterexamples |
| QA | the verifier (`verifier/`) via `gate.py` | T0 build/static, T1 differential vs GnuCOBOL, T2 exhaustive / JBMC per paragraph, T3 contracts |
| reviewer | a read-only `Agent` | comments on a green package's diff (advisory, recorded in the evidence) |
| integrator | `gitops.py` | `--no-ff` merge into `main` under one lock |
| librarian | `kbstage.Overlay.curate` | folds agents' findings with valid evidence into the KB overlay at wave boundaries |
| staff engineer | you | notes, plan approval, failed packages (their branches are kept) |

### Work packages and waves
`planner/ordering`: one package per program (programs that call each other form one package); a package's wave is
one more than the highest wave of the packages it calls, so callees are always migrated, verified and merged
first. Packages that call an out-of-scope program are blocked. Each running package gets
`OUT/worktrees/WP-X` on branch `wp/WP-X` from current `main`; its engineer may write only `<Class>*.java` in its
module's package (`ToolPolicy` guard + the tool itself), may read its programs, their callees, the copybooks, the
KB and the migrated repo.

### The gate
`submit` snapshots the worktree to `OUT/verify/WP-X/S-NNNN/target` and runs the verifier under its venv on a COBOL
view holding the package's programs, their transitive callees and the copybooks (`gate_runner.py`). Policy:
**red** on any counterexample (T1 mismatch, T2 FAIL, T3 FAIL) or build/static failure; **error** (a free retry)
when the verifier itself fails; **green** otherwise. Proofs the tools can't attempt (I/O, division, strings) or
can't finish don't block: the ledger records them per paragraph with the reason. The previous report is passed
on every resubmission so random inputs rotate. After the last package of a module merges, the module gate
re-verifies all of the module's programs together on `main`.

### KB during the run
Agents never edit the KB. `report_finding` appends to `OUT/kb_overlay/findings.jsonl` (kind, subject, detail,
evidence refs `src:FILE:LINE`, `program:ID`, `unit:PROG.PARA`, `field:PROG.NAME`). At each wave boundary the
curator accepts findings whose evidence exists into `learned.json` (new overlay version), sends verifier gaps to
a human and rejects the rest with the reason. Later briefs include accepted facts for their programs.

## Demo
`demo/estate` is a small original batch system (copybooks, a subprogram called by two programs, a JCL job, one
EXEC SQL program that is out of scope); `demo/replay` holds reference translations and two planted bugs.
```
bin/migrate run demo/estate --out /tmp/demo-run --llm replay:demo/replay --notes-file demo/notes.txt --yes
```
The replay stand-in drives the same tools a model would; the KB, plan, worktrees, verifier (including the
counterexample that catches each planted bug), merges and report are all real. The report labels replay runs.

Last run (about 12 minutes, 3 workers):
- **Packages:** 9 of 10 merged; MEMBSYNC skipped (EXEC SQL).
- **Plan:** 3 modules, 2 waves. FEECALC comes before its callers FEEASSES and STMTGEN.
- **Planted bugs:**
  - FEECALC: caught through the subprogram driver (interest -00000.02 expected, -00000.01 actual).
  - LOANAGE: caught by differential testing (RETURN-CODE 8 expected, 0 actual).
  - Both were repaired and re-verified.
- **Module gates:** 3 of 3 green.
- **Paragraphs:** 55 in total; 15 proven (complete JBMC bounds), 40 tested (I/O, CALL, division, ROUNDED
  multiplication timeouts).
- **Composition:** FEEASSES and STMTGEN are composed: they were tested with the verified FEECALC linked on both sides.

## Files
`project.py` run directory + state · `notes.py` · `kbstage.py` Phase 0 + scope + KB facts + overlay ·
`planstage.py` · `conventions.py` frozen decisions · `scaffold.py` wave 0 · `gitops.py` · `gate.py` +
`gate_runner.py` · `tools.py` · `engineer.py` engineer + reviewer · `orchestrator.py` · `ledger.py` ·
`llms.py` · `replay.py` · `cli.py`.

## Known limitations
- Only the Java target has a verifier gate.
- Real-LLM runs have not been benchmarked here (no API key in this environment); every test and the demo use the
  replay stand-in or scripted LLMs.
- One class per program (the verifier's mapping) means data stays field-per-item; the plan's shared record types
  are documented in each module's package-info, not generated.
- The reviewer is advisory; the curator is deterministic (evidence must exist), not an LLM.
