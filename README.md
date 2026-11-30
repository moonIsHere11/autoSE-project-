# A verified migration harness for legacy COBOL

An agentic harness that migrates COBOL estates to Java. Engineer agents write the Java, but **the LLM never decides
whether its code is correct**: an independent verifier compiles the Java and runs it against the real COBOL
(GnuCOBOL) on generated inputs, and its counterexamples are fed back to the agent until it passes or the attempt
budget runs out. Programs the verifier cannot run (EXEC CICS / SQL, VSAM, calls outside the estate) go to a tests
lane, where a QA agent writes ports and tests first and the engineer implements against them.

Course project, Autonomous Software Engineering. Proposal: `Project Proposal - Verified Migration
Harness-1.pdf`; mid-submission report: `midreport.pdf`.

## Architecture

```
COBOL estate
  -> Phase 0  knowledge base (phase0/)      inventory, parse, data layout, control/data flow, hazards, coverage
  -> plan     architecture + order (planner/) modules (Louvain clustering), work packages, migration DAG
  -> run      engineer agents (harness/, migrate/)  one git worktree per package, 4 in parallel
  -> gate     verified lane: verifier (verifier/)    T0 build, T1 differential vs GnuCOBOL, T2 proofs, counterexamples
              tests lane:    QA-first tests          QA agent writes ports + tests, engineer implements against them
  -> merge    module gates, report, ledger
```

| directory | what |
| --- | --- |
| `phase0/` | Phase 0 knowledge base: `phase0 build/query/report/eval` (README, ADRs, evaluation in `phase0/eval/RESULTS.md`) |
| `planner/` | architecture planner and migration ordering |
| `harness/`, `adapters/` | agent loop, tools, LLM adapters (Groq, Anthropic API, local Claude Code CLI, replay) |
| `migrate/` | end-to-end CLI `bin/migrate` (run, resume, status, report, score, table); see `migrate/README.md` |
| `verifier/`, `runtimes/` | independent COBOL -> Java/Python/Go verifier and the `cobolrt` runtime libraries |
| `bench/repos/` | benchmark datasets (real, unmodified open-source COBOL; provenance in `bench/repos/README.md`) |
| `test/` | ablation study platform and committed results (`test/README.md`, `test/results/`) |
| `tests/` | unit and integration tests |
| `docs/` | design, decisions, pipeline (`HARNESS_PIPELINE.md`), spec, limitations, results |

## Setup

Linux or WSL, Docker, Python 3.11+, git, about 16 GB RAM. For model runs: the Claude Code CLI logged in
(`claudecode:` adapter, no API key), or `GROQ_API_KEY` / `ANTHROPIC_API_KEY`.

```
make venv        # ~/.venvs/cobol-verifier
make image       # Docker image cobol-verifier-toolchain:0.1.0 (GnuCOBOL 3.2, JDK 17)
make runtimes    # runtimes/build/java/cobolrt.jar
```

## Tests

```
make test          # fast unit tests (no Docker, no model)
make test-docker   # tests that run GnuCOBOL / JDK 17 in the toolchain image (slow)
make lint typecheck
python3 -m unittest discover -s tests/migrate -t .   # harness end-to-end (git + Docker, no LLM)
```

## Reproducible demo (no model, no key)

```
bin/migrate run demo/estate --out /tmp/demo-run --llm replay:demo/replay --notes-file demo/notes.txt --yes
```

Takes about 5-10 minutes (every submission is verified against GnuCOBOL in Docker). `demo/estate` is a small batch system (copybooks, a shared subprogram, a JCL job, one out-of-scope EXEC SQL
program). The replay stand-in drives the same tools a model would; the KB, plan, worktrees, verifier (including
the counterexamples that catch two planted bugs), merges and report are real.

KB and plan only, no model usage: `bin/migrate run bench/repos/carddemo --out /tmp/cd --yes --no-notes --no-plan-agent --until plan`.

## Evaluation

**Phase 0 knowledge base** (`phase0/eval/RESULTS.md`), each claim checked against an independent oracle:
100% of source lines accounted for on D1/D2 (98.7% on CardDemo, rest listed with a reason); data layout vs the
cobc listing: 5,559 comparisons, 0 mismatches; control flow vs GnuCOBOL traces: 0 violations in 18,511 transitions;
reads/writes vs the interpreter: 0 violations (Phase 1's analyser: 179); deterministic builds.

**Ablation study** (`test/README.md`, raw evidence in `test/results/`). Same model (Haiku 5.5, effort low), same
input; only the harness differs. `harness` = full lean harness; `no-kb` = without the Phase 0 knowledge base;
`claude-code` = plain headless Claude Code with a task file. Merged = package passed QA's tests.

| dataset | programs | harness merged | no-kb merged | claude-code (Java class / builds) |
| --- | --- | --- | --- | --- |
| AWS CardDemo | 31 | 25 (84 min) | 20 (83 min) | 25 / yes (16 min, $3.84) |
| IBM CICS GenApp | 31 | 25 (70 min) | 29 (78 min) | invalid run (skipped every program; fixed in `7cf2ca4`) |
| IBM Summit Health | 29 | 25 (65 min) | 21 (59 min) | invalid run (same cause) |

**Verified lane** (`cwxt-payroll`, 3 programs, judged by the independent verifier against GnuCOBOL): verifier pass `harness` 2/3 (6 min, 81k tokens), `no-kb` 2/3 (17 min), `no-verifier` 1/3 (14 min, 267k tokens), `claude-code` 2/3 (14 min, $0.93). Without verifier feedback one more program is wrong and the run uses about 3x the tokens.

Reading: the knowledge base helped on CardDemo (+5) and Health APIs (+4) but not on GenApp (-4); one repetition
each and runs are not deterministic, so this is suggestive, not significant. All three datasets are tests lane only
(CICS/DB2/VSAM), so they measure the harness's ability to migrate at scale, not verified equivalence; the
verified-lane datasets in `test/README.md` Part B are where the verifier ablation applies.

## Known failures and limitations

* `claude-code` arm on CardDemo: the headless session ended while its own sub-agents were still working, so 6
  programs got no class; it is scored on coverage and compilation only, never on behaviour.
* The scorer reports `0/3` verified on CardDemo: it puts three programs in scope that cannot be linked against
  GnuCOBOL (calls to `CEEDAYS`, `MVSWAIT`, and `CBSTM03B` reported as undefined); this is a scorer scoping issue,
  not evidence about the Java.
* Tests-lane correctness rests on QA-written tests, which are weaker than the COBOL oracle.
* Verifier limitations: `docs/LIMITATIONS.md`. Phase 0 limitations: `phase0/eval/RESULTS.md` section 5.

## Use of AI tools (disclosure)

* **Inside the system:** engineer, QA and curator agents use Claude Haiku 5.5 through the local Claude Code CLI
  (ablation runs), Groq-hosted models during development, and local Ollama models (qwen2.5:3b, qwen3.5:9b,
  qwen35-9b-a2) for Phase 0's optional paragraph summaries. All prompts are in the repository (`harness/prompt.py`,
  `migrate/`, `bench/claude_code_arm.sh`); every model output of the ablation runs is logged in
  `test/results/*/*/r1/run.log` and `ledger.json`.
* **Building the system:** Claude Code (Anthropic) was used as a coding assistant for substantial parts of the
  implementation, tests and documentation; the design plans and specs it worked from are in `docs/superpowers/`
  and the Phase 0 working log in `phase0/notes.md`. Its output was verified by the unit tests (`tests/`), lint and
  type checks (`make lint typecheck`), the independent oracles of the Phase 0 evaluation, and the verifier; every
  fix found that way is recorded in `phase0/notes.md` and the commit history. The team reviewed, modified and can
  explain all submitted code.
