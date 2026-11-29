# End-to-end migration: KB → plan → orchestrated, verified edits → migrated repo

Status: approved direction (conversation 2026-11-29: "the entire plan LGTM", verification items 1 and 2,
"scope this for a course project level and implement the entire thing"). Builds on
`2026-11-26-agent-loop-and-architecture-planner-design.md` (harness `Agent`, architecture planner).

## Intent

A course-project prototype of an agentic COBOL → Java migration that a professor can watch end to end:
one command takes a directory of COBOL, builds a knowledge base, plans the target architecture and the
order of work, runs a small "team" of agents that write Java in isolated git worktrees, and lets code
reach the migrated repo only through an independent verifier, where formal verification is part of the
gate. Not production grade; honest about what each check proves.

## Goals

1. `bin/migrate run INPUT --out OUT`: copies INPUT to `OUT/source`, asks the user for notes that go
   straight into the KB, builds the KB (Phase 0), plans (architecture planner + new ordering step),
   migrates, and writes `OUT/REPORT.md` plus a verification ledger. `resume`, `status`, `report`
   subcommands. Non-interactive with `--yes --notes-file F`.
2. Deterministic orchestration (no LLM in control flow): leaf-first waves over the CALL graph, work
   packages run in parallel (one engineer agent each) in their own git worktree, merged into
   `OUT/migrated` `main` only when the verifier gate is green; a module gate re-verifies a whole module
   once its last package lands.
3. Verification:
   - **Counterexample-guided repair (item 1).** Engineer `submit` → verifier (T0 build/static, T1
     differential vs GnuCOBOL, T2 exhaustive / JBMC per paragraph) → concrete counterexamples back
     to the agent → fix → resubmit. The agent cannot see or edit the equivalence harness (tool policy and
     path guards). Every counterexample is kept in the package's evidence.
   - **Composition across programs (item 2).** Programs are verified leaf-first. The verifier links each
     program's statically CALLed subprograms into the GnuCOBOL oracle, so a caller is differentially
     tested together with its real callees on both sides, and the COBOL model (interpreter) executes
     CALL, so the T2b validation gate and per-paragraph proofs also apply to programs that CALL.
     Subprograms (LINKAGE) are driven through generated drivers. A ledger records, per paragraph, the
     strongest evidence (proven / bounded / tested / not applicable + reason) and composes it per
     program (all paragraphs + all callees) and per module (all programs + module gate).
4. KB updates during the run: agents file typed findings (append-only log); a deterministic curator
   accepts those whose evidence exists at each wave boundary into a versioned overlay
   (`kb_overlay/learned.json`, new overlay version); later briefs include accepted facts; everything
   else is listed for a human in the report. User notes live in `kb_overlay/notes.json` (outside `kb/`, which Phase 0 rebuilds from scratch).

## Non-goals / anti-goals

- No EXEC SQL / CICS / indexed files: such programs are reported out of scope (verifier cannot check them).
- No large refactors: one class per program (the verifier's mapping), grouped into module packages.
- Anti-goal: anything that lets an agent mark its own work correct, or that reports a test as a proof.
- No UI beyond the CLI and the Markdown report.

## Approaches considered

- **Orchestrator as an LLM agent** (planner of planners): flexible, but the control flow is known
  (DAG, gate, merge), and an LLM scheduler adds cost and non-determinism. Rejected.
- **One big agent with sub-agents sharing a checkout:** parallel writes conflict and implicit decisions
  diverge (Cognition). Rejected.
- **Chosen: deterministic DAG scheduler + one linear engineer agent per work package in its own
  worktree + deterministic gate + integrator.** Parallelism comes from packages that are independent
  by construction (disjoint files, callees already merged).

## Design

### Run directory
```
OUT/ config.yaml  state.json  REPORT.md  ledger.json
     source/            copy of INPUT (read-only for agents)
     kb/                Phase 0 KB (rebuilt by Phase 0; never edited by agents)
     kb_overlay/        notes.json, findings.jsonl, learned.json, version (the run's own KB layer)
     plan/              architecture.{json,md} (planner part 1), order.{json,md} (part 2)
     migrated/          git repo, branch main = verified code only; AGENTS.md map, build.sh, src/main/java/app/...
     worktrees/WP-*/    one git worktree per running package (branch wp/WP-*)
     verify/WP-*/S-NN/  gate inputs/outputs per submission; verify/modules/<module>/
     runs/events.jsonl  every agent/tool/gate/merge event
```

### Ordering (planner part 2, `planner/ordering`)
Program graph from the KB CALL edges (caller → callee). Strongly connected components become one work
package; otherwise one package per program. Waves = longest path from the leaves (callees first).
Out-of-scope programs (strict parse failed, EXEC SQL/CICS, non-sequential files) become `skipped`
packages and block their callers. Output `plan/order.json` (schema 1.0) and `plan/order.md`.

### Wave 0 (deterministic scaffold)
`git init` in `migrated/`, `AGENTS.md` (map: layout, conventions the verifier relies on, CALL
convention, user notes, where the KB is), `build.sh`, module packages with `package-info.java`
holding the module purpose. Commit "wave 0". These are the frozen decisions every package consumes.

### Work package lifecycle
`pending → ready (all deps merged) → running → green → merged` or `failed` / `blocked` / `skipped`.
Running: `git worktree add worktrees/WP-X -b wp/WP-X main` (main already contains the callees), build
the brief, run the engineer, on green commit + evidence file, integrator merges `--no-ff` under a lock,
worktree removed (branch kept). Failure after the attempt budget: branch kept unmerged, dependents
blocked. State is persisted in `state.json` after every transition (resume skips merged packages).

### Engineer agent (harness `Agent`)
Prompt sections: role + workflow, Java conventions (the verifier's mapping), CALL convention,
AGENTS.md excerpt, brief (programs, target package and classes, KB context packet from Phase 0,
callee class signatures from main, user notes and learned facts that mention these programs).
Tools: `kb_program`, `kb_field`, `kb_search` (KB first), `read_source`/`search_source` (the package's
programs and copybooks; read-only), `read_migrated` (main, read-only), `write_file` (guarded: only the
package's class files and helpers in its module package, inside its worktree), `build`, `submit`,
`report_finding`, `notes`. Stops when the gate is green or attempts are spent.

### Verifier gate
Submission = snapshot of the worktree (no .git). COBOL view = the package's programs + transitive
callees + all copybooks. Runs `verifier.api.verify` under the verifier venv (subprocess), tiers from the
required tier (`tested` = T0+T1, `bounded` = +T2, `proven` = +T3), previous report passed so random
inputs rotate. Report converted with the existing `adapters/verifiers/nan/convert.py`; feedback text via
`harness.feedback.format_verdict`. Verifier infrastructure errors are free retries.

### CALL convention (Java)
A subprogram (`PROCEDURE DIVISION USING`) is a class `PascalCase(PROGRAM-ID)` with
`public static int call(byte[]... args)`: each argument is the caller's data item storage (exact COBOL
bytes); the callee decodes its LINKAGE items from them on entry, writes them back on exit, and returns
RETURN-CODE. Callers encode their USING items to bytes, call, decode back. `cobolrt.Codec` does the
byte encodings. BY CONTENT = pass a copy.

### Verifier changes (small, contained)
1. GnuCOBOL builds link the transitive static CALL targets present in the COBOL directory.
2. IR lowers `CALL 'LITERAL' [USING [BY REFERENCE|BY CONTENT] identifier ...] [END-CALL]`; the
   interpreter executes it against the callee's IR with LINKAGE items bound to the caller's bytes
   (BY CONTENT: copies), callee WORKING-STORAGE persistent across calls, GOBACK / EXIT PROGRAM return.
   T2b treats a paragraph whose PERFORM closure contains CALL as not applicable ("CALL: covered by T1
   with linked callees"); other paragraphs of the program become eligible.
3. Subprograms get a generated driver pair (COBOL driver ACCEPTs every LINKAGE elementary item,
   CALLs, DISPLAYs them; the Java driver does the same through the CALL convention), so they are
   differentially tested before any caller exists.

### LLMs
`--llm` picks an adapter: `groq:<model>` (existing), `openai:<model>` (any OpenAI-compatible endpoint
via `OPENAI_BASE_URL`/`OPENAI_API_KEY`: OpenAI, OpenRouter, Ollama, vLLM), `anthropic:<model>`,
and `replay:<dir>`: a deterministic stand-in that writes reference translations (optionally with a
planted bug on the first attempt) so the whole pipeline, including the counterexample loop, can be
shown and tested without an API key. Replay runs are labelled as such in the report.

### Reviewer
Optional LLM reviewer (read-only tools) comments on a green package before merge: conventions, plan
fit, suspicious constants. Advisory (comments go to the evidence and report), never a gate.

### Report and ledger
`ledger.json`: per paragraph evidence and tier; per program `proven`/`bounded`/`tested`/`unchecked`
and whether all callees are verified ("composed"); per module the module gate result. `REPORT.md`:
summary table, per-module coverage of proof vs testing, counterexamples found and fixed, findings
awaiting a human, out-of-scope programs, LLM usage.

## Left to the builder
Exact tool output formats, prompt wording, the demo estate's programs, default worker count (2),
attempt budget (5), how much of the KB context packet to inline.
