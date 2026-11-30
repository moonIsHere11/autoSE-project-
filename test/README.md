# Testing platform: ablation study

How to run the ablation study on the migration harness, what each arm means, which datasets to use, and who runs
what. Everything is scripted: you run one command per dataset and commit the evidence it saves.

## 1. What we are testing

Question: **how much does each part of the harness contribute to the migrated Java?**

Same model, same effort, same input; only the harness differs.

| arm | what runs | what it tells us |
| --- | --- | --- |
| `harness` | the full harness: KB, plan, engineer agents in git worktrees, verifier gate with counterexample repair (verified lane) or QA-written tests (tests lane), reviewer | the reference result |
| `no-kb` | the full harness, but engineers get no KB facts, no notes and no KB tools (`--no-kb`) | value of the Phase 0 knowledge base |
| `no-verifier` | the full harness, but the in-run gate only checks that the Java compiles (`--no-verifier`): no differential tests, no proofs, no counterexamples | value of the verifier feedback loop |
| `claude-code` | plain headless Claude Code with a task file (conventions + "migrate everything"), no harness, `bench/claude_code_arm.sh` | what the model does on its own |

**Model:** every arm uses Haiku 5.5 (`claude-haiku-5-5`) at effort `low`, through the local Claude Code CLI
(`claudecode:` adapter, your own claude.ai login, no API key). Do not change model, effort, `WORKERS` (default 4)
or `ATTEMPTS` (default 3 submissions per work package) between arms or teammates, or the numbers are not comparable.

**Lean configuration.** To keep runs short, every harness arm drops the parts that do not change what gets merged:
the **reviewer** agent (advisory comments only, never a verdict) and the **planner** agent (the deterministic plan is
used, which is also reproducible), and no notes. The KB, the plan and order, QA-first tests, the verifier gate,
counterexample repair, module gates and the KB curator all stay. So "the harness" in this study is that lean
configuration; say so in the write-up.

### Two kinds of evidence, and what each dataset can show

The harness migrates every program, in one of two lanes:

* **verified lane**: the verifier can run the program against GnuCOBOL. `bin/migrate score` then judges the final
  Java of *any* arm the same way: stdout, output files and exit code compared with GnuCOBOL, a program **passes**
  when all its paragraphs are accepted. This is the strong evidence and the only one that can compare all four arms.
* **tests lane**: programs the verifier cannot run (EXEC CICS / EXEC SQL, VSAM and indexed files, SORT, calls to
  services outside the repo, or callers of those). A QA agent writes ports and tests first, the engineer implements
  against them, and the gate runs QA's tests. There is no COBOL oracle, so this is weaker evidence.

**The three assigned datasets (CardDemo, GenApp, Health APIs) are 100% tests lane.** Consequences:

* `migrate score` has nothing to verify on them (programs in scope = 0), so there is **no verifier pass rate** and
  **`no-verifier` is the same run as `harness`** (the scripts skip it). These datasets cannot say anything about
  the value of the verifier.
* What they do measure: whether the harness (plan, QA-first, tests gate, KB) gets large real CICS/DB2/VSAM estates
  migrated at scale, how `harness` compares with `no-kb`, and (weakly) with plain Claude Code.
* `claude-code` has no QA tests to be judged by, so for it we only record whether each COBOL program got a Java
  class and whether the tree compiles with JDK 17. That is coverage, not correctness. Say so in the write-up.

The verifier ablation needs the small verified-lane datasets in Part B below.

## 2. Datasets

All in `bench/repos/`, all unmodified real code. Provenance, licences and screening evidence: `bench/repos/README.md`
and each `SOURCE.md`.

### Part A: the study datasets, one per member

| dataset | programs | COBOL lines | lanes (verified / tests) | what it is | member |
| --- | --- | --- | --- | --- | --- |
| `carddemo` | 31 | 20.6k | 0 / 31 | AWS CardDemo (Apache-2.0): credit-card app, 11 batch programs over VSAM, 17 CICS online programs with BMS maps, 3 call IBM services (`CEEDAYS`...). The biggest. | **Member 1** |
| `genapp` | 31 | 9.0k | 0 / 31 | IBM CICS GenApp (EPL-2.0): insurance customer/policy transactions, CICS + DB2 + VSAM. | **Member 2** |
| `health-apis` | 29 | 6.1k | 0 / 29 | IBM Summit Health (Apache-2.0): patients, medications, thresholds, visits; CICS + DB2 with wrapper programs. | **Member 3** |

Replace "Member N" with names. `carddemo` is about 2-3x the others in lines and cost; give it to whoever has the
most usage headroom. Each member runs **`harness`, `no-kb` and `claude-code`** on their dataset (3 runs each).

**Cost warning:** about 30 work packages per dataset, up to 3 attempts each, one headless Claude Code call per
agent step. Expect hours per arm and substantial usage on your plan. Do `harness` first and look at its report
before spending on the other arms. Repeats (`REP=2`, `REP=3`) are worth it only if you have budget left, because
runs are not deterministic.

### Part B: small verified-lane datasets (needed for the verifier ablation)

Nobody is assigned yet. These are cheap (minutes to an hour per arm) and are the only datasets where all four arms,
including `no-verifier`, and the pass rate mean something. Recommended: one member runs them as a bonus.

| dataset | programs | lines | what |
| --- | --- | --- | --- |
| `cwxt-payroll` | 3 | 917 | payroll with CALLs, COMP-3, REDEFINES, PARM linkage; the hardest of the three |
| `aoc2021-galoisgirl` | 8 | 679 | Advent of Code 2021 days 1-4: file loops, UNSTRING, tables |
| `cowol` | 4 | 186 | MTM-contest report, FIZZBUZZ, hello worlds |

### Other staged datasets (extras)

`waro` (9 programs, 9 verified), `wopo` (10, 7 verified / 3 tests), `destiny-auto-parts` (6, 3 / 3),
`carddemo-batch` (5, 0 / 5: the CardDemo transaction batch path). Mixed-lane ones (`wopo`, `destiny-auto-parts`)
exercise both lanes in one run. Totals and rationale: `bench/repos/README.md`.

## 3. Setup (once per machine)

Linux or WSL, Docker, Python 3.11+, git, about 16 GB RAM, and the Claude Code CLI logged in (`claude --version`;
then `/login`). Each teammate uses their **own** Claude login; the runs use that login's usage.

```
git fetch origin
git checkout ablation-testing           # the branch that contains this directory
make venv                               # ~/.venvs/cobol-verifier
make image                              # Docker image cobol-verifier-toolchain:0.1.0 (a few GB, takes a while)
make runtimes                           # runtimes/build/java/cobolrt.jar
```

Check the install without spending any model usage (builds the KB and the plan only):

```
bin/migrate run bench/repos/genapp --out /tmp/genapp-check --yes --no-notes --no-plan-agent --until plan
```

Expected for GenApp: `31 programs, 13 copybooks`, `Lanes: 0 verified (against GnuCOBOL), 31 tests`. Then see what an arm
will run (nothing is executed):

```
DRY=1 test/run_arm.sh genapp harness
```

Optional: `python3 -m unittest discover -s tests/migrate -t .` (git and Docker, no LLM).

## 4. Running

Your dataset, all its arms (`harness`, `no-kb`, `claude-code` for Part A):

```
MEMBER=yourname test/run_dataset.sh genapp        # or carddemo, or health-apis
```

It runs the arms one after the other, scores/records each, and prints the summary. Stop with Ctrl-C and run the
same command again to continue; finished arms are skipped. Run it in `tmux`/`screen`. One arm at a time; do not run
two datasets at once on 16 GB. `ARMS="harness" test/run_dataset.sh genapp` runs only some arms.

One arm, or a repeat:

```
MEMBER=yourname test/run_arm.sh genapp no-kb          # repetition 1
MEMBER=yourname test/run_arm.sh genapp no-kb 2        # repetition 2
```

What `run_arm.sh` runs:

| arm | command |
| --- | --- |
| `harness` | `bin/migrate run bench/repos/REPO --out out/ablation/REPO/harness/r1 --llm claudecode:claude-haiku-5-5 --workers 4 --attempts 3 --no-reviewer --no-plan-agent --no-notes --yes` |
| `no-kb` | same, plus `--no-kb` |
| `no-verifier` | same, plus `--no-verifier` (verified-lane datasets only) |
| `claude-code` | `bench/claude_code_arm.sh bench/repos/REPO out/ablation/REPO/claude-code/r1 claude-haiku-5-5 low` |

Then it scores (`bin/migrate score`), computes coverage (`test/stats.py`), and copies the evidence to
`test/results/REPO/ARM/rN/`:

| file | content |
| --- | --- |
| `meta.json` | who, when, model, workers, attempts, harness commit, exit codes, run seconds |
| `ledger.json`, `REPORT.md` | harness arms: per-package status, lane, attempts, QA test failures, repair rounds, tokens |
| `score.json` | the verifier's pass/fail per program (empty scope on Part A datasets) |
| `stats.json` | programs with a Java class / total; `builds` for the claude-code arm |
| `claude_result.json`, `claude_time.json` | claude-code arm: Claude Code's own result (includes cost) and wall time |
| `run.log` | the full console log |

The full run directories (`out/ablation/...`: worktrees, verifier workspaces, Java) stay local and are git-ignored.
Keep them until the study is written up, in case a result needs inspecting.

## 5. Reading the results

```
test/table.sh                    # every dataset saved so far
test/table.sh genapp             # one dataset
bin/migrate status out/ablation/genapp/harness/r1      # per-package status of a harness run
```

Columns (also documented in `test/summarize.py`):

| column | meaning |
| --- | --- |
| `verified pass` | programs the independent verifier passed / in its scope; `n/a` on all-tests-lane datasets |
| `merged` | work packages merged / total (harness arms) |
| `tests lane` | tests-lane packages merged / total: QA's tests passed |
| `QA catches` | tests-lane packages where a QA test failed at least once (the QA-first gate doing something) |
| `repairs` | verifier repair rounds (verified lane only) |
| `attempts` | submissions across all packages (a proxy for how hard the model found it) |
| `with class` | COBOL programs that ended up with a Java class (every arm) |
| `builds` | claude-code arm: whether the final tree compiles with JDK 17 |
| `tokens` | harness: model tokens in / out; claude-code: cost reported by Claude Code |

Each harness `REPORT.md` shows, per package, the lane, the reason for it, attempts and what QA caught.
For Part B datasets, `score.json` `programs.<ID>.blockers` says why a program failed (T1 mismatch, build failure,
no Java class), and `bin/migrate table test/results/REPO/*/*/score.json` gives the verifier-only table.

### How strong is the tests-lane gate? (bug injection)

On tests-lane datasets there is no COBOL oracle, so "merged" only means "the model's code agrees with the model's
tests". `test/mutation.py` measures how much that is worth: it injects one small fault at a time into each merged
program's Java (flip a comparison, `==` to `!=`, `+` to `-`, `&&` to `||`, change an integer literal, flip a boolean
return), recompiles only that class, and runs that program's own QA test the way the gate does. A mutant the test fails
on is *caught*. No model calls; about 5 minutes per run directory.

```
python3 test/mutation.py out/ablation/genapp/harness/r1 test/results/genapp/harness/r1/mutation.json --per-program 12
```

Report the **logic-fault** kill rate (comparisons, arithmetic, boolean), not the overall one: changing an integer literal
is noisy (buffer sizes and offsets are often harmless). The kill rate is a lower bound, since some mutants are equivalent
to the original. Result on `genapp` (12 mutants per program, seed 0): logic faults caught 59% (`harness`) and 60%
(`no-kb`); boundary changes (`>=` to `>`, `<=` to `<`) are the weak spot. See `mutation.json` next to each arm's evidence.

Hypotheses, not results: `harness` >= `no-kb` on merged/attempts; `claude-code` has high coverage but nothing
checks it. A failed arm is a result: record it, do not retry until it passes.

## 6. Sharing your results

```
git pull --rebase origin ablation-testing
git add test/results
git commit -m "test: <dataset> ablation results (<yourname>)"
git push origin ablation-testing
```

Each member only adds files under their own dataset's folder, so there are no merge conflicts.

## 7. Troubleshooting

* **Usage or rate limits:** the adapter retries network errors and overload with backoff for up to about 15 minutes
  before a package is marked failed. If your plan's limit is hit, wait, then continue with
  `bin/migrate resume out/ablation/REPO/ARM/rN --llm claudecode:claude-haiku-5-5` and score it again
  (`bin/migrate score out/ablation/REPO/ARM/rN`). Add `--retry-failed` to retry failed packages. After a resume,
  copy the evidence yourself or delete the run directory and rerun the arm.
* **Usage limit hit (`DISCARDED: model calls failed`):** a run cut short by your account's 5-hour limit or an API error
  is not a result (packages fail instantly with `llm_error` and would score as zeros), so `run_arm.sh` throws it away
  (log kept as `out/ablation/REPO/ARM/rN.discarded.log`), exits non-zero, and `run_dataset.sh` stops. Wait for the limit
  to reset (the message says when) and rerun the same command; finished arms are skipped. A big dataset can use
  most of a window by itself (`genapp`: about 10M input tokens over 2.3 hours for two arms), so run one big
  dataset per window, or small datasets first.
* **`runtimes/build/java` is a symlink:** do not do that. The verifier bind-mounts `runtimes/build` into its container and
  the link dangles there, so every subprogram driver fails to compile ("cannot find symbol Display") and looks like a
  model failure. `run_arm.sh` refuses to start; run `make runtimes` in this checkout.
* **`run_arm.sh` says the run directory exists:** an earlier run was interrupted or you are repeating an arm. Resume
  it as above, delete it, or use the next repetition number.
* **Packages `failed` or `blocked`:** the run exits 1, which is normal on big estates. Evidence is still saved. The
  failed package's branch (`wp/WP-X`) is kept in `<run>/migrated`.
* **Stopping everything:** kill by PID (`pgrep -af migrate.cli`), not `pkill -f claude`, which also kills your own
  Claude sessions. `docker ps` should then show no containers.
* **Docker permission denied:** add your user to the `docker` group.
* **Host `javac` is old:** it does not matter. All builds, the scorer and the `claude-code` arm's `build.sh` use JDK 17
  in the toolchain image.

## 8. Files

| path | what |
| --- | --- |
| `test/run_arm.sh`, `run_dataset.sh`, `table.sh` | runners and summary |
| `test/stats.py`, `test/summarize.py` | coverage stats per run; results table |
| `test/mutation.py` | bug injection: how many injected faults the QA tests catch |
| `test/results/` | committed evidence, `REPO/ARM/rN/` |
| `bin/migrate` | the harness CLI: `run`, `resume`, `status`, `report`, `score`, `table`; see `migrate/README.md` |
| `bench/claude_code_arm.sh` | the Claude Code arm |
| `bench/repos/` | datasets, with `README.md` (origin, licences, screening, rejected candidates) |
| `migrate/score.py` | the verifier scorer |
| `docs/` | design notes (`HARNESS_PIPELINE.md`, `SPEC.md`, `LIMITATIONS.md`) |
