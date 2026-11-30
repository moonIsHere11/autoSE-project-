# Testing platform: ablation study

How to run the ablation study on the migration harness, what each arm means, which datasets to use, and who runs
what. Everything is scripted: you run one command per dataset and commit the evidence it saves.

## 1. What we are testing

Question: **how much does each part of the harness contribute to the correctness of the migrated Java?**

Same model, same effort, same input, same independent scorer; only the harness differs.

| arm | what runs | what it tells us |
| --- | --- | --- |
| `harness` | the full harness: KB, plan, engineer agents in git worktrees, verifier gate with counterexample repair, reviewer | the reference result |
| `no-kb` | the full harness, but engineers get no KB facts, no notes and no KB tools (`--no-kb`) | value of the Phase 0 knowledge base |
| `no-verifier` | the full harness, but the in-run gate only checks that the Java compiles (`--no-verifier`): no differential tests, no proofs, no counterexamples to repair from | value of the verifier feedback loop |
| `claude-code` | plain headless Claude Code with a task file (conventions + "migrate everything"), no harness, `bench/claude_code_arm.sh` | what the model does on its own |

**Model:** every arm uses Haiku 5.5 (`claude-haiku-5-5`) at effort `low`, through the local Claude Code CLI
(`claudecode:` adapter, your own claude.ai login, no API key). Do not change model, effort, `WORKERS` (default 2),
or attempts (default 5) between arms or between teammates, or the numbers are not comparable.

**The scorer is the same for all four arms** (`bin/migrate score`, code in `migrate/score.py`): after the arm is
finished, the verifier runs once over every in-scope COBOL program against the arm's final Java (tiers 0-2, fast
mode, seed 0), comparing stdout, output files and exit code with GnuCOBOL. A program **passes** when every one of its
paragraphs is accepted with no blocker; a program with no Java class fails. Paragraphs are also labelled
`proven` (complete JBMC bounds) / `bounded` / `tested` (differential tests only) / `unchecked`.

Headline metric: **programs passed / programs in scope**. Secondary: paragraph levels, run time, tokens and repair
rounds (in each run's `REPORT.md`).

## 2. Datasets

Three small real COBOL repositories, all from the X-COBOL dataset (human-written, published before 2023), all in
`bench/repos/`. Every program is in the **verified lane** (the verifier can run it against GnuCOBOL), so all four
arms are meaningful on all three. Provenance, licences and screening evidence: `bench/repos/README.md` and each
`SOURCE.md`.

| dataset | programs | lines (non-comment) | what is in it | member |
| --- | --- | --- | --- | --- |
| `cwxt-payroll` | 3 | 917 (679) | Compuware training payroll: main program + 2 static subprograms, shared copybook, COMP-3, REDEFINES, PARM linkage, `ACCEPT FROM DATE`. The most mainframe-like and the hardest. | **Member 1** |
| `aoc2021-galoisgirl` | 8 | 679 (578) | Advent of Code 2021 days 1-4 (parts a/b): file loops, NUMVAL, UNSTRING, 1-3 dimensional tables. | **Member 2** |
| `cowol` | 4 | 186 (147) | IBM Master the Mainframe programs: a report with NUMVAL-C and numeric-edited fields, FIZZBUZZ, hello worlds. Cheapest. | **Member 3** |

Replace "Member N" with names. Each member runs **all four arms on their own dataset** (4 runs each, 12 in total).
If someone has spare budget, repeat with `REP=2`, `REP=3` (runs are not deterministic; 3 repeats per cell is what
makes the comparison believable).

### Optional larger datasets (not part of the 3-way split)

Also staged in `bench/repos/`. Run only if the main study is done and you want scale. Real-model runs on them
cost hours and a lot of usage.

| dataset | programs / lines | verified / tests lane | note |
| --- | --- | --- | --- |
| `waro` | 9 / 0.4k | 9 / 0 | deepest CALL graph; knuth-shuffle uses `FUNCTION RANDOM` |
| `wopo` | 10 / 3.0k | 7 / 3 | IRC bot; string and CALL logic, 3 programs use indexed files |
| `destiny-auto-parts` | 6 / 1.9k | 3 / 3 | parts/suppliers batch with copybooks; `CEEDAYS` calls |
| `carddemo-batch` | 5 / 2.7k | 0 / 5 | AWS CardDemo transaction batch (VSAM) |
| `carddemo` | 31 / 20.6k | 0 / 31 | full AWS CardDemo, 11 batch + 17 CICS |
| `genapp` | 31 / 9.0k | 0 / 31 | IBM CICS GenApp (CICS/DB2) |
| `health-apis` | 29 / 6.1k | 0 / 29 | IBM Summit Health (CICS/DB2) |

**Lanes.** Programs the verifier cannot run (EXEC SQL/CICS, VSAM/indexed files, SORT, calls to programs outside the
repo) go to the **tests lane**: a QA agent writes ports + tests first, the engineer implements against them, and
the gate runs QA's tests. That is weaker evidence than the verifier, and `migrate score` can only judge verified-lane
programs. So on the tests-lane datasets, `no-verifier` is identical to `harness` and the table says nothing about the
verifier. Use them for the "does the harness work at scale" question, not for the ablation.

## 3. Setup (once per machine)

Linux or WSL, Docker, Python 3.11+, git, about 16 GB RAM, and the Claude Code CLI logged in (`claude --version`;
`claude` then `/login`). Each teammate uses their **own** Claude login, and the runs use that login's usage.

```
git fetch origin
git checkout ablation-testing           # the branch that contains this directory
make venv                               # ~/.venvs/cobol-verifier
make image                              # Docker image cobol-verifier-toolchain:0.1.0 (a few GB, takes a while)
make runtimes                           # runtimes/build/java/cobolrt.jar
```

Check it works without spending any model usage (builds the KB and the plan only):

```
bin/migrate run bench/repos/cowol --out /tmp/cowol-check --yes --no-notes --no-plan-agent --until plan
```

Expected: `4 programs, 0 copybooks`, `Lanes: 4 verified (against GnuCOBOL), 0 tests`. Then check what each arm will run
(nothing is executed):

```
DRY=1 test/run_arm.sh cowol harness
```

Optional fast checks: `python3 -m unittest discover -s tests/migrate -t .` (git and Docker, no LLM).

## 4. Running

One dataset, all four arms (this is your job):

```
MEMBER=yourname test/run_dataset.sh cwxt-payroll        # or aoc2021-galoisgirl, or cowol
```

It runs `harness`, `no-kb`, `no-verifier`, `claude-code` one after the other, scores each, and prints the table.
Stop with Ctrl-C and run the same command again to continue; finished arms are skipped.
Run in `tmux`/`screen`, because it takes a while. One arm at a time; do not run two datasets at once on 16 GB.

One arm, or a repeat:

```
MEMBER=yourname test/run_arm.sh cwxt-payroll no-kb            # repetition 1
MEMBER=yourname test/run_arm.sh cwxt-payroll no-kb 2          # repetition 2
```

What `run_arm.sh` does for the arm:

| arm | command it runs |
| --- | --- |
| `harness` | `bin/migrate run bench/repos/REPO --out out/ablation/REPO/harness/r1 --llm claudecode:claude-haiku-5-5 --workers 2 --no-notes --yes` |
| `no-kb` | same, plus `--no-kb` |
| `no-verifier` | same, plus `--no-verifier` |
| `claude-code` | `bench/claude_code_arm.sh bench/repos/REPO out/ablation/REPO/claude-code/r1 claude-haiku-5-5 low` |

then scores it: `bin/migrate score <run dir>` (the Claude Code arm: `--source <run>/source --target <run>/migrated`),
and copies the evidence to `test/results/REPO/ARM/rN/`:

| file | content |
| --- | --- |
| `score.json` | the scorer's result: programs passed, per-program blockers, paragraph levels |
| `meta.json` | who, when, model, workers, harness commit, exit codes, run and score seconds |
| `REPORT.md`, `ledger.json` | the harness run's report: packages merged/failed, attempts, repair rounds, tokens (harness arms) |
| `claude_result.json`, `claude_time.json` | Claude Code's own result and wall time (claude-code arm) |
| `run.log` | the full console log |

The full run directories (`out/ablation/...`, worktrees, verifier workspaces, Java) stay local and are git-ignored.
Keep them until the study is written up in case a result needs to be inspected.

## 5. Looking at results

```
test/table.sh                    # every dataset saved so far
test/table.sh cwxt-payroll       # one dataset
bin/migrate status out/ablation/cwxt-payroll/harness/r1      # per-package status of a harness run
```

The table has one row per arm and repetition: programs passed, pass rate, and paragraph counts per level.
In `score.json`, `programs.<ID>.blockers` says why a program failed (a T1 mismatch, a build failure, no Java class).
The harness `REPORT.md` shows, per package, the attempts needed and which verifier findings caused repairs.

What to expect (hypotheses, not results): `harness` >= `no-kb` >= `no-verifier`; `claude-code` shows what the
model does with no checker. A failed arm is a result: record it, do not retry until it passes.

## 6. Sharing your results

```
git add test/results
git commit -m "test: <dataset> ablation results (<yourname>)"
git push origin ablation-testing
```

Each member only adds files under their own dataset's folder, so there are no merge conflicts. Pull before you push
(`git pull --rebase origin ablation-testing`).

## 7. Troubleshooting

* **Usage or rate limits:** the adapter retries network errors and overload with backoff for up to about 15 minutes
  before a package is marked failed. If your plan's limit is hit, wait, then continue with
  `bin/migrate resume out/ablation/REPO/ARM/rN --llm claudecode:claude-haiku-5-5` and `bin/migrate score <that dir>`.
  Add `--retry-failed` to retry packages that failed.
* **`run_arm.sh` says the run directory exists:** an earlier run was interrupted or you are repeating an arm.
  Resume it as above, delete it, or use the next repetition number.
* **Packages `failed` or `blocked`:** the run exits 1, and that is normal for hard programs. The score still runs.
  The failed package's branch (`wp/WP-X`) is kept in `<run>/migrated`.
* **Stopping everything:** kill by PID (`pgrep -af migrate.cli`), not `pkill -f claude`, which also kills your own
  Claude sessions. Then `docker ps` should show no containers left.
* **Docker permission denied:** add your user to the `docker` group, or run with a user that can use Docker.
* **`javac` on the host is old:** it does not matter. All builds, the scorer, and the `claude-code` arm's `build.sh` use
  JDK 17 inside the toolchain image.
* **`unknown arm`/`no such dataset`:** names are exactly those in the tables above.

## 8. Files

| path | what |
| --- | --- |
| `test/run_arm.sh`, `run_dataset.sh`, `table.sh` | the runners (this directory) |
| `test/results/` | committed evidence, `REPO/ARM/rN/` |
| `bin/migrate` | the harness CLI: `run`, `resume`, `status`, `report`, `score`, `table`; see `migrate/README.md` |
| `bench/claude_code_arm.sh` | the Claude Code arm |
| `bench/repos/` | datasets, `README.md` has origin, licences, screening evidence and rejected candidates |
| `migrate/score.py` | the scorer |
| `docs/` | design notes (`HARNESS_PIPELINE.md`, `SPEC.md`, `LIMITATIONS.md`) |
