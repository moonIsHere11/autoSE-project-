---
title: "Verified Migration Harness: En Route to Verification-First Agentic COBOL Migration"
author:
  - name: "AV Aditya"
  - name: "Mohit Sriram"
  - name: "Nandini Chakaravarthy"
affiliation: "IIIT Hyderabad, Hyderabad, India"
venue: "AutoSE (CS6.403) Course Project, Final Report, Monsoon 2026"
keywords: "Agentic AI, LLM, COBOL, Code Migration, Formal Verification, Differential Testing, Software Engineering Harness"
---

# Abstract

COBOL still runs core banking, insurance and payment systems, but the engineers who understand it are retiring, and
migrating it to a modern language is risky because small semantic differences (silent truncation, `ROUNDED`, sign
handling, record layouts) change money. LLMs write readable Java, yet a single prompt or a general-purpose coding agent
cannot fit an estate in its context, cannot say whether its output behaves like the original, and gives no guarantee
about what it skipped. We propose a *verification-first agentic harness* that decomposes migration of a whole COBOL
estate into specialised roles: a static **Knowledge Extractor**, a **Planner** that orders work leaf-first, parallel
**Generator** agents (engineer and QA) in isolated git worktrees, independent **Validators** (an LLM-free verifier that
runs the original program under GnuCOBOL as the oracle, plus QA-written tests where no oracle exists), and a
**Librarian** that curates what the agents learn. A deterministic orchestrator, not an LLM, controls the flow, and code
reaches the migrated repository only through a validator gate. We instantiate the approach for COBOL to Java and
evaluate it in an ablation study on three real IBM/AWS estates (91 programs, 35.7k lines of CICS, DB2 and VSAM code),
comparing the full harness, a harness without the knowledge base, and plain Claude Code, all with the same model
(Haiku 5.5, low effort). With one repetition per cell, the harness merged 75 of 91 work packages against 70 without the
knowledge base (it helped on two estates and hurt on one) at about 26% more tokens per migrated program. Plain Claude
Code covered only 18 of 31 CardDemo programs in about a fifth of the time, with a partially broken tree and no check on
its output, and only that one of the three baseline runs is valid. Counterexample repair was not exercised in this
study, so the verifier is validated separately on a planted-bug corpus: no false positives, but 75% of planted Java bugs
caught, short of our 90% target.

# 1 Introduction

Large COBOL estates remain in production because they encode business rules that nobody has written down elsewhere:
how interest is accrued, how a payroll run rounds, which record layout a downstream batch job expects. Industry
estimates put COBOL behind a large share of banking and card-processing systems, while the people who can read it are
approaching retirement and mainframe hosting remains expensive. Migration is therefore a recurring need, and failed
migrations (TSB Bank 2018, Queensland Health payroll 2010) show that the cost of getting it wrong is public and large.

LLMs make readable translation feasible, but translation is not the hard part; *showing that the translation behaves
like the original* is. Bugs that LLMs introduce when translating code are frequent and subtle [2], and COBOL adds its
own traps: fixed-point `PIC` arithmetic that silently truncates high-order digits, `ROUNDED` and `ON SIZE ERROR`
rules, unsigned fields that drop signs, `REDEFINES` overlays, zoned and packed decimals, `GO TO` and fall-through
paragraphs. A Java translation using `double` can be off by a cent and still look perfectly reasonable.

The obvious approaches fall short. A single prompt cannot hold a 20k-line estate with copybooks, JCL and BMS maps. A
general coding agent (ReAct-style [8] read, grep, write, build loops, or tools such as Claude Code [17]) fills its
context with raw reads, explores blind in a language where `COPY` and `PERFORM` hide the real structure, treats the
repository as one job, forgets what it learned between sessions, and judges its own work by whether the code compiles.
In a migration the original program already defines correct behaviour, so equivalence can be *checked mechanically*;
generic harnesses do not exploit this.

We therefore propose an agentic, verification-first harness and make four contributions:

1. **A role-decomposed architecture** (Section 3) in which static analysis, planning, generation and validation are
   separate agent groups coordinated by a deterministic orchestrator, with the human architect in the loop.
2. **An independent verification gate** with a tiered evidence ladder (build and static rules, differential testing
   against GnuCOBOL, bounded proofs, contracts) that returns concrete counterexamples to the generator, plus a
   **two-lane design** that still migrates programs the oracle cannot run (CICS, DB2, VSAM) with QA-first tests and
   labels them as weaker evidence. The gate is validated on a planted-bug corpus; the ablation exercises only its tests
   lane.
3. **A reproducible ablation platform** (Section 4) comparing the full harness, a harness without its knowledge base,
   and plain Claude Code, on three real estates, with metrics that separate *coverage*, *evidence strength* and *cost*.
4. **An open implementation** with datasets, scripts and saved run evidence (see Availability).

The rest of the paper is structured as follows. Section 2 gives the motivation and overview and explains each design
decision. Section 3 describes the agents and the verifier. Section 4 details the experiments, metrics and results. Section 5 discusses related work and Section 6 concludes.

# 2 Motivation and Overview

**Why plain agents struggle here.** Our mid-evaluation analysis identified five mismatches between
generic coding harnesses and COBOL migration: (i) no *independent evaluation layer*: the repository's own tests are
usually missing, and a compiler plus differential execution is needed for behavioural equivalence; (ii) no *task
decomposition or dependency ordering*: copybooks, called programs and CICS chains form a graph; (iii) no continually
updated *knowledge base*: every attempt surfaces facts (a field's true precision, a shared record layout) that are
discarded; (iv) no *durability*: a migration may run for days and must resume knowing which units merged, failed or
were never attempted; (v) *blind exploration*: COBOL defeats `grep`. On CardDemo alone our static analyser finds 180
silent-truncation sites, 168 silent-overflow sites, 152 group `MOVE`s, 138 number/text `MOVE`s, 86 `GO TO`s and 63
sign losses, none of which a compiler flags.

**Overview.** Figure 1 shows the harness. Following the decomposition used in agentic knowledge-management work [12],
we split the problem into role-specific agent groups under a central orchestrator, supervised by a human *staff
engineer* who supplies business notes, approves the plan and handles packages that fail. The approach rests on five
benefits:

**Decomposition.** A whole estate is split into *work packages* (a program plus the programs it calls) grouped into
modules, and migrated in *waves* so callees are migrated, verified and merged before their callers.

**Specialisation.** Each role has its own prompt, tools and permissions (an engineer can write only its own package's
Java; QA writes tests the engineer may not edit; the curator never writes code).

**Collaboration.** Agents hand artefacts to each other: the KB feeds briefs, QA's tests constrain the engineer, the
verifier's counterexamples drive repair, and accepted findings flow back into the KB for later packages.

**Validation and refinement.** Nothing merges until an *independent* validator says so; a red verdict returns the exact
failing input, expected and actual output, and the loop repeats within an attempt budget. If the budget is exhausted,
the package is *abstained* with its branch kept, never silently accepted.

**Determinism where it matters.** The orchestrator, planner draft, verifier, gate policy and curator contain no LLM, so
the same inputs give the same decisions and a crashed run resumes from its ledger.

![Figure 1: The harness: role-specific agent groups coordinated by a deterministic orchestrator. Dashed arrows are feedback loops.](figures/fig1_architecture.png){#fig:arch .wide width=100%}

**What we did and why.** Table 1 lists the main design decisions and their rationale; Section 3 describes the
components in detail.

Table: Table 1: Design decisions and why we made them. [wide]

| What we did | Why |
|---|---|
| Narrowed the proposal (Java 8 to 17, C to Rust) to **COBOL to Java** | The original program defines correct behaviour and can be run (GnuCOBOL 3.2), so equivalence is checkable; the domain is high-stakes and trap-rich |
| The **verifier contains no LLM** and takes expected values only from running COBOL | A model must never grade its own work; generated tests or comments are never used as a specification |
| Every result carries an **explicit status and evidence level** (proven, bounded, tested, QA-tests) | A tool crash or an unattempted proof must never look like a pass; readers can see how strong each claim is |
| **Counterexample-guided repair**: red verdicts return input, expected, actual, COBOL and Java lines | Concrete failures are far easier for a small model to fix than "tests failed"; failure causes map to the same gap ids as the hazard hints |
| **Deterministic Phase 0 KB** (layouts, call and data flow, 21 semantic gaps, 27 mapping rules) | Replaces blind `grep`; spends the model's small context only on writing Java; the KB is versioned and checked on every submission |
| **Leaf-first waves** over the CALL graph; callees linked into the oracle | Callers are tested against real, already-verified callees, so composition is evidenced, not assumed |
| **One git worktree per package**, merge to `main` only on green | Parallel agents cannot corrupt each other; `main` is always verified code; failed branches stay inspectable |
| **Tool policy and path guards** on the engineer | The agent cannot edit the equivalence harness or QA's tests, and cannot game the check |
| **Two lanes**: verified lane (oracle) and tests lane (QA-first tests, ports for SQL/CICS/VSAM) | Real estates are mostly CICS/DB2/VSAM, which no oracle can run; skipping them would hide most of the estate |
| **Append-only findings plus an evidence-checking curator** instead of free-text notes | Facts are not re-derived and unsupported claims cannot enter the KB |
| **Lean configuration** in the study (no reviewer, no planner agent, no notes), 3 attempts, 4 workers | Keeps runs to about an hour or two, and every dropped part is advisory or has a deterministic fallback |

# 3 Harness Agents

The harness is a multi-agent system coordinated by a deterministic **Orchestrator** and supervised by a human staff
engineer, as shown in Figure 1. We describe the groups in turn (Table 2 summarises them). As in prior agentic work, the
list is an initial configuration, not an exhaustive one.

Table: Table 2: Agent groups, whether they use an LLM, and what they produce.

| Group | LLM? | Role | Output |
|---|---|---|---|
| Knowledge Extractor | no | parse COBOL once, expand `COPY`, build data dictionary, call and data flow, hazards | versioned KB, context packs |
| Planner | review only | cluster programs into modules; order packages leaf-first; assign lanes | `architecture.json`, `order.json` |
| Engineer | yes | migrate one package; build; submit; repair | Java on branch `wp/WP-X` |
| QA | yes | tests lane: write Ports and tests before the code | `*Ports.java`, `*Test.java` |
| Validators | reviewer only | decide red, green or error; module re-verification | verdict, ledger entry |
| Librarian | no | fold evidenced findings into the KB overlay | `learned.json` |

## 3.1 Knowledge Extractor

A tolerant COBOL analyser (about 0.8 s on CardDemo) expands `COPY ... REPLACING`, builds a data dictionary from every
`PIC` (digits, scale, sign, usage, offsets, `REDEFINES`), and records per paragraph what it reads, writes, performs and
calls, including dynamic call targets traced to their `MOVE`. A **hazard scanner** ties each trap (truncation, overflow
without `ON SIZE ERROR`, sign loss, group `MOVE`) to a semantic-gap id with a fix hint, using the same ids the verifier
reports on failure. A **context-pack builder** gives each package a budgeted brief (source, field types, hazards, callee
signatures, data producers and consumers [13]) in which each section has its own cap so source cannot starve hazards.
Engineers query the KB through narrow typed tools instead of reading raw files.

## 3.2 Planner

The architecture planner builds a weighted program graph (calls, shared copybooks, data written by one program and read
by another, shared JCL jobs, vocabulary similarity), clusters it with Louvain [7] into modules within a size band,
extracts utilities, and assigns data-store owners. An optional planner agent reviews low-confidence programs through
edit tools that require evidence references. The *ordering* step creates one work package per program (mutually
calling programs share one), computes each package's wave as one plus the highest wave of its callees, and marks
packages that call an out-of-scope or missing program as *blocked*.

## 3.3 Generator agents

An **engineer** agent works on one package in its own worktree with a few narrow tools (read and search the COBOL and
KB, write files, build, submit, report a finding). Context is kept small by clipping tool output, eliding old results
while keeping call and result pairing valid, and re-pinning a notes scratchpad each turn. On submit, the harness
freezes an immutable snapshot and sends it to the gate. In the **tests lane** a **QA** agent first writes a *Ports*
interface per external system (SQL statements, CICS commands, indexed-file operations) and plain-Java tests with
in-memory fakes, deriving expected values from reading the COBOL, never from running Java. The engineer implements
against them and may *dispute* a test through a finding but not edit it.

## 3.4 Validator agents

The **verifier gate** (no LLM) runs in a pinned Docker sandbox with no network and treats generated code as untrusted.
Table 3 lists its tiers; the gate policy is *red* on any counterexample or build/static failure, *error* (a free retry)
when the tooling itself fails, and *green* otherwise; proofs that cannot be attempted (I/O, division, strings) are
recorded with their reason, not counted as failures. Previous reports are passed back so random inputs rotate between
attempts. After a module's last package merges, a **module gate** re-verifies the whole module on `main`. In the tests
lane the gate runs QA's tests. An advisory **reviewer** comments on green diffs but never decides.

Table: Table 3: Verification tiers (verified lane) and the evidence they give.

| Tier | Checks | Evidence |
|---|---|---|
| T0 | Java builds; static rules (no `double` for decimals, no clock/network, no hard-coded outputs, every paragraph mapped, counterexample constants not copied) | necessary, not sufficient |
| T1 | differential run of COBOL and Java on boundary, literal-seeded and random inputs; stdout, files and exit code compared byte for byte | strong testing |
| T1u | random PIC-domain states through one paragraph, compared with a reference (emitted Java, or the validated COBOL model for Python and Go) | localises a failure to a paragraph |
| T2a / T2b | exhaustive input enumeration for small programs; JBMC bounded proof that a paragraph equals its Java method | proof where eligible |
| T3 | OpenJML contracts derived from the COBOL (ranges, frame, exact result) | proof where eligible |

## 3.5 Librarian

Agents never edit the KB. They append typed findings (with evidence such as `src:FILE:LINE` or `unit:PROG.PARA`) to a
log. At each wave boundary a deterministic **curator** accepts findings whose evidence exists into a new overlay
version, escalates verifier gaps to a human, and rejects the rest with a reason, so later briefs include what earlier
packages learned without unsupported facts entering the KB.

# 4 Experiments

To test whether the harness is effective and which parts matter, we instantiate it for **COBOL to Java** and run an
ablation study. The source code, datasets and saved run evidence are in the repository (see Availability).

## 4.1 Agentic Migration Workflow

One command runs the pipeline: `migrate run INPUT --llm claudecode:claude-haiku-5-5 --workers 4 --attempts 3
--no-reviewer --no-plan-agent --no-notes`. The workflow builds the KB, scans scope (EXEC SQL, EXEC CICS, indexed
files, SORT, strict-parse failures decide the lane), plans modules and waves, runs wave 0 (a deterministic scaffold:
shared runtime, conventions), then runs leaf-first waves in parallel. Each package follows the loop in Figure 2: the
engineer submits, the gate answers, and the loop repeats until green or the attempt budget is spent. This *lean
configuration* keeps the KB, plan and order, QA-first tests, the gate, counterexample repair, module gates and the
curator, and drops only advisory or optional parts (reviewer, planner agent, notes). It is also the cheaper and more
reproducible configuration. Runs are not deterministic, which we discuss in Section 4.4.

![Figure 2: Lifecycle of one work package: the lane is chosen by whether the verifier can run the program against GnuCOBOL.](figures/fig2_lanes.png){#fig:lanes width=100%}

## 4.2 Evaluation Setup

**Datasets.** Table 4 lists the study datasets: three real, unmodified estates, one per team member. All are 100%
tests lane, which has consequences for what can be measured (below). Small verified-lane repositories (CWXT payroll,
AoC 2021, COWOL, taken from X-COBOL [1]) are staged for the verifier ablation and a separate verifier validation uses a 14-program, 101-paragraph
corpus with planted bugs.

Table: Table 4: Study datasets (all real, unmodified code).

| Dataset | Programs | COBOL lines | Lanes (verified / tests) | Description |
|---|---|---|---|---|
| CardDemo (AWS) | 31 | 20.6k | 0 / 31 | credit-card app: 11 VSAM batch programs, 17 CICS online programs with BMS maps, 3 calls to IBM services |
| GenApp (IBM CICS) | 31 | 9.0k | 0 / 31 | insurance customer and policy transactions on CICS, DB2 and VSAM |
| Health APIs (IBM) | 29 | 6.1k | 0 / 29 | patients, medications, thresholds, visits; CICS and DB2 with wrapper programs |

**Configurations (arms).** We compare the system with a single-agent baseline (plain Claude Code), and add an
ablation. Every arm uses the same model, Haiku 5.5 (`claude-haiku-5-5`) at effort `low`, through
the Claude Code CLI, on the same input:

* **Harness**: the full lean harness described above;
* **No-KB**: the same, but engineers get no KB facts, notes or KB tools (`--no-kb`): the value of the knowledge base;
* **Claude Code**: plain headless Claude Code with a task file (the same Java and ports conventions plus "migrate
  everything"), no harness: what the model does on its own;
* **No-verifier** (build-only gate): defined, but identical to Harness on the tests-lane datasets, so it is reserved for
  the small verified-lane datasets.

This gives 3 datasets $\times$ 3 arms = 9 planned runs, one repetition each. Seven are valid. The first plain-agent
attempts on GenApp and Health APIs skipped every program because of a task-file defect (fixed in harness commit
`7cf2ca4`): the GenApp run was discarded, and the Health APIs run, made before the fix, is excluded as invalid
(Tables 6 and 7).

**Protocol.** Each member runs their own dataset with a single scripted command that executes the arms in order,
scores them and saves the evidence (`meta.json`, `ledger.json`, `REPORT.md`, `score.json`, `stats.json`, `run.log`)
under `test/results/DATASET/ARM/rN/`. Workers (4), attempts (3), model and effort are fixed across arms and members.
A failed or partial arm is recorded as a result and not re-run until it passes.

**Metrics.** Because the tests lane has no COBOL oracle, we separate *coverage*, *evidence strength* and *cost* instead
of reporting one pass rate (Table 5).

Table: Table 5: Metrics, what each measures and which arms it applies to. [wide]

| Metric | Definition | Arms |
|---|---|---|
| Class coverage | COBOL programs with a Java class in the final tree / programs | all |
| Builds | final tree compiles with JDK 17 | all (harness arms: each merge is built by the gate; the final tree is not rebuilt) |
| Merged | work packages merged to `main` / total | harness, no-KB |
| QA-gated merged | tests-lane packages whose QA tests passed / total | harness, no-KB |
| QA catches | tests-lane packages where a QA test failed at least once before green | harness, no-KB |
| First-try rate | packages merged on attempt 1 / packages merged | harness, no-KB |
| Attempts per merged | submissions / merged packages (effort proxy) | harness, no-KB |
| Failed and blocked | packages not merged, with reason (budget, tests, callee) | harness, no-KB |
| Tokens, USD, minutes | model tokens in/out (engineer and QA agents; Claude Code: from its usage report) and USD where reported; wall clock; tokens and minutes per program with a Java class | all |
| Verifier validation | false positives on correct translations; planted-bug detection per tier; paragraphs by level | verifier |

Coverage and test passes do not measure code *quality*, and QA's tests are only a reading of the COBOL; we did not run
a blind rating study (Section 6).

**Hypotheses** (judged at the end of Section 4.3): H1, the harness covers at least as many programs as plain Claude Code and attaches
evidence that the plain agent lacks; H2, the harness is at least as good as No-KB on merged packages, attempts and
tokens; H3, the gates catch real defects (QA catches above zero; the verifier gives no false positives and catches most
planted bugs, against a target of 90% in the proposal); H4, the harness costs more tokens per run but not more per
*evidenced* program. A failed hypothesis is a finding.

## 4.3 Results

All numbers come from the saved evidence in `test/results/` (Haiku 5.5, effort low, one repetition per cell) through
`report/fill_results.py`, apart from Table 8, which is copied from the verifier self-test (`docs/RESULTS.md`).
"Invalid" marks a plain-agent run that migrated nothing and is excluded.

**RQ1 (effectiveness).** Does the harness migrate real CICS, DB2 and VSAM estates more completely than plain Claude
Code, and with what evidence? Table 6 reports coverage, builds and merge outcomes per dataset and arm.

<!-- BEGIN:main -->
Table: Table 6: RQ1 and RQ2: coverage and merge outcomes per dataset and arm (one repetition).

| Dataset | Arm | Class coverage | Builds | Merged | QA catches | First-try | Attempts / merged | Failed / blocked |
|---|---|---|---|---|---|---|---|---|
| CardDemo | Harness | 25/31 | by gate | 25/31 | 1 | 24/25 | 1.0 | 6 / 0 |
| CardDemo | No-KB | 20/31 | by gate | 20/31 | 1 | 19/20 | 1.1 | 11 / 0 |
| CardDemo | Claude Code | 18/31 | partial | n/a | n/a | n/a | n/a | n/a |
| GenApp | Harness | 25/31 | by gate | 25/31 | 3 | 22/25 | 1.1 | 6 / 0 |
| GenApp | No-KB | 29/31 | by gate | 29/31 | 0 | 29/29 | 1.0 | 2 / 0 |
| GenApp | Claude Code | not run | not run | not run | not run | not run | not run | not run |
| Health APIs | Harness | 25/29 | by gate | 25/29 | 0 | 25/25 | 1.0 | 1 / 3 |
| Health APIs | No-KB | 21/29 | by gate | 21/29 | 3 | 18/21 | 1.1 | 4 / 4 |
| Health APIs | Claude Code | invalid | invalid | invalid | invalid | invalid | invalid | invalid |
<!-- END:main -->

*Finding.* On CardDemo, the only estate with a valid baseline, the harness migrated 25 of 31 programs against
18 for plain Claude Code, whose tree only partially compiles (several generated classes have unresolved imports and type
errors). The baseline took 16 minutes against 84, but its headless session ended while its own sub-agents were still
working (13 programs got no class or a broken one) and nothing checks its code beyond attempting compilation, whereas
every harness-merged package passed QA's tests before reaching `main`.
Across the three estates the harness merged 75 of 91 packages, 71 of them on the first submission. Its 16 unmerged
packages (Table 9) were mostly generation limits, not gate rejections: 7 ran out of step budget, 4 exhausted their
attempts, 2 gave up, and 3 were blocked by a failed callee.

**RQ2 (knowledge base).** How much does the Phase 0 KB contribute? The Harness and No-KB rows of Table 6 differ only
in `--no-kb`, and Table 7 adds their token and time cost.

*Finding.* The KB's effect is not consistent. Removing it lowered merges on CardDemo (20 against 25) and Health APIs
(21 against 25) but raised them on GenApp (29 against 25), 70 against 75 in total. The unmerged sets of the two arms
barely overlap (3 programs on CardDemo, none on GenApp, 1 on Health APIs), which suggests that run-to-run variance
explains a large part of the differences. The KB did not reduce effort either: attempts per merged package were 1.0 to
1.1 in both arms, and the KB arm used 16% to 36% more tokens per migrated program.

**RQ3 (cost).** What does each arm cost per migrated program? Table 7 reports wall clock, tokens and Claude Code's
reported USD cost.

<!-- BEGIN:cost -->
Table: Table 7: RQ2 and RQ3: cost per dataset and arm. Harness tokens include engineer and QA agents; Claude Code input includes cache reads and writes; "class" = program with a Java class.

| Dataset | Arm | Minutes | Tokens in (k) | Tokens out (k) | USD | Tokens / class (k) | Minutes / class |
|---|---|---|---|---|---|---|---|
| CardDemo | Harness | 84 | 15567 | 1974 | n/a | 702 | 3.3 |
| CardDemo | No-KB | 83 | 10395 | 1730 | n/a | 606 | 4.2 |
| CardDemo | Claude Code | 16 | 26164 | 1692 | 3.84 | 1548 | 0.9 |
| GenApp | Harness | 70 | 9583 | 2036 | n/a | 465 | 2.8 |
| GenApp | No-KB | 78 | 8773 | 1948 | n/a | 370 | 2.7 |
| GenApp | Claude Code | not run | not run | not run | not run | not run | not run |
| Health APIs | Harness | 65 | 8462 | 1974 | n/a | 417 | 2.6 |
| Health APIs | No-KB | 59 | 4977 | 1465 | n/a | 307 | 2.8 |
| Health APIs | Claude Code | invalid | invalid | invalid | invalid | invalid | invalid |
<!-- END:cost -->

*Finding.* Both harness arms needed about the same wall clock in total (219 and 220 minutes over the three estates) and
the harness used more tokens: 33.6M input and 6.0M output against 24.1M and 5.1M, i.e. about 528k against 418k tokens
per migrated program (26% more). Engineer and QA agents both count; QA agents alone used 3.7M of the 8.5M input tokens
on Health APIs. Claude Code's CardDemo run cost 3.84 USD and 1.7M output tokens, but its input figure is dominated by
cache reads and is not comparable with the harness (the harness runs on a subscription login and reports no USD).

**RQ4 (gates and failure modes).** What do the gates catch, how trustworthy is the verifier, and why do packages
fail? Table 8 reports the verifier's validation on the planted-bug corpus, and Table 9 classifies unmerged packages.

Table: Table 8: RQ4a: verifier validation on the planted-bug corpus (Java: 14 programs, 101 paragraphs, all tiers; Python and Go: a 6-program, 39-paragraph subset, fast mode without T3). Source: verifier self-test.

| Measure | Java | Python | Go |
|---|---|---|---|
| False positives on correct translations | 0 | 0 | 0 |
| Paragraphs accepted / total | 97 / 101 | 39 / 39 | 39 / 39 |
| Paragraphs at level 2 or 3 (proof) | 18 | 16 | 16 |
| Planted bugs caught (all) | 75% (41/55) | 75% (18/24) | 88% (21/24) |
| Caught, of those that change behaviour | 80% (41/51) | 90% (18/20) | 91% (21/23) |
| Caught by T0 / T1 / T2 / T3 | 4 / 37 / 7 / 0 | 1 / 16 / 11 / n/a | 1 / 20 / 12 / n/a |

<!-- BEGIN:failures -->
Table: Table 9: RQ4b: reasons packages were not merged (harness arms).

| Dataset | Arm | Out of step budget | Attempts exhausted | Model gave up | Blocked by callee | Other |
|---|---|---|---|---|---|---|
| CardDemo | Harness | 3 | 2 | 1 | 0 | 0 |
| CardDemo | No-KB | 7 | 1 | 3 | 0 | 0 |
| GenApp | Harness | 3 | 2 | 1 | 0 | 0 |
| GenApp | No-KB | 2 | 0 | 0 | 0 | 0 |
| Health APIs | Harness | 1 | 0 | 0 | 3 | 0 |
| Health APIs | No-KB | 2 | 2 | 0 | 4 | 0 |
<!-- END:failures -->

*Finding.* On the verifier corpus there were no false positives, and differential testing (T1) does almost all the
catching: of 55 planted Java bugs, 41 (75%) were caught, 37 by T1, 7 by exhaustive enumeration (T2a, only for programs
small enough) and none by bounded proofs or contracts (T2b, T3), which were eligible for only 7% and 16% of
paragraphs. This misses the 90% target of our proposal (80% of the bugs that change behaviour). In the ablation,
no verified-lane program was run, so the repair loop on verifier counterexamples was not exercised (zero repair rounds
in all six harness runs). The gate that did work was QA-first testing: 4 packages per arm (4 of 91) failed a QA test and
were merged after one repair. The defects were concrete, for example a message length of 23 instead of 24 characters for
the "Transaction ended" text (GenApp `LGTESTP3` in the Harness arm, Health APIs `HCAZMENU` in No-KB), a missing
`MAPFAIL` branch on the first `RECEIVE` (`HCMAPL01`), a missing `LINK` to the error queue program and an unguarded
absent COMMAREA (`LGAPDB01`), and a `NumberFormatException` on empty input (`COTRN00C`). Unmerged programs were not
systematically larger than merged ones (CardDemo harness: 565 against 691 lines on average).

**Hypotheses.** *H1* (harness covers at least as much as plain Claude Code and attaches evidence it lacks)
holds: the harness migrated 39% more programs (25 against 18) with QA-gated evidence on every merge, while the baseline produced partially broken code with no verification. *H2* (harness at least
as good as No-KB) holds only in part: more packages merged overall (75 against 70) and equal attempts, but reversed on
GenApp and 26% more tokens. *H3* (gates catch real defects) holds in part: no false positives and real QA catches, but
the 90% detection target was missed (75%). *H4* (more tokens per run, but not per evidenced program) cannot be
evaluated, since the baseline has no tests to count as evidence; the first half holds.

## 4.4 Phase 0 Knowledge Base Evaluation

The KB is built deterministically (zero LLM tokens) and evaluated independently against three oracles: GnuCOBOL 3.2
listings and runtime probes (E3), `-ftraceall` execution traces (E2, E4) and the verifier's byte-level interpreter (E5).
Table 10 summarises the results on three datasets: D1 (14 seed-corpus programs), D2 (24 additional programs) and D3
(CardDemo, 44 programs).

Table: Table 10: Phase 0 KB evaluation headlines. [wide]

| Eval | Measure | Result |
|---|---|---|
| E1 | Classification and coverage (D1 / D2 / D3) | 100% / 100% / 98.7% of lines accounted for; 0 unexplained lines |
| E2 | Units found in GnuCOBOL traces | 100% (2097 traces); span starts match 100% of 18511 entries |
| E3 | Data-dictionary attributes vs cobc listing and probes | 100% exact match on 5559 comparisons; 710 fields aligned, 0 mismatches |
| E4 | Control-flow soundness | 0 violations in 18511 observed transitions; 57.2% of 187 static edges exercised |
| E5 | Data-flow soundness (model-based) | 0 write violations (288 checks), 0 read violations (1415 perturbations) |
| E8 | Determinism | Identical output across repeated builds; 0 LLM tokens |
| E10 | Metamorphic (renaming, format) | 34/34 isomorphic renames; 37/38 format conversions identical |
| E9 | Contract and e2e | Schema-valid, gap ids closed, runtime byte-identical, e2e loop pass |

Table: Table 11: Phase 0 vs Phase 1's tolerant analyser on shared metrics.

| Metric | Phase 0 | Phase 1 |
|---|---|---|
| E3 scale (probe) | 1.000 | 0.997 |
| E3 offset (probe) | 1.000 | 0.000 |
| E3 byte_length (probe) | 1.000 | 0.000 |
| E5 write violations | 0 | 133 |
| E5 read violations | 0 | 46 |

Phase 0 recovers exact byte offsets and lengths (Phase 1 does not state them) and has zero data-flow
soundness violations where Phase 1 has 179, mostly from unexpanded `INITIALIZE`, missing `PERFORM VARYING`
control items and `REDEFINES` aliasing.

On CardDemo (D3), Phase 0 identifies 1795 hazard sites across 9 gap categories (Table 4 of Section 2 lists the
category definitions). The hazard scanner detects 175 silent-truncation, 162 silent-overflow, 152 group `MOVE`,
130 number/text `MOVE`, 90 `GO TO`, 63 sign-loss and 350 packed-decimal sites, none of which a compiler flags.
The KB build takes 0.097 s per 1000 lines on CardDemo (cold), and the full evaluation suite completes in under
2 minutes.

## 4.5 Threats to Validity

*Construct.* On the tests lane the oracle is QA's reading of the COBOL, not the COBOL's own output, so QA-gated merges
are weaker evidence than verified-lane passes; the Claude Code arm has no QA tests and is judged only by coverage and
compilation. *Internal.* Runs are not deterministic and each cell is one repetition; only one of three plain-agent
baselines is valid, and its session ended before its sub-agents finished; members ran on different machines and plan
limits, so wall-clock time is only roughly comparable; the lean configuration removes the reviewer and planner agent.
The scorer also puts three CardDemo programs in the verified scope that cannot be linked against GnuCOBOL (calls to
`CEEDAYS`, `MVSWAIT`, `CBSTM03B`); this is a scoping issue, not evidence about the Java. *External.* Three estates and one small model at low effort: conclusions may not transfer to other estates,
dialects (the reference is GnuCOBOL 3.2, not IBM Enterprise COBOL) or models. The verifier ablation cannot be answered on
these datasets because none has verified-lane programs. *Conclusion.* Without repetitions we report counts, not
significance, and treat differences as indicative.

# 5 Related Work

*LLM code translation.* Early neural translation was evaluated with unit tests [3]; later studies show that LLM
translations contain frequent, subtle bugs [2], and COBOL-specific benchmarks such as COBOLEval [16] test generation
rather than whole-estate migration. Industrial tools split into rule-based refactoring (for example AWS Mainframe
Modernization with Blu Age), which is deterministic but yields hard-to-maintain "JOBOL", and LLM assistants (for example
IBM watsonx Code Assistant), which rely on builds, tests and human review. Running old and new systems side by side is
standard practice and is what our T1 tier automates.

*Verified translation.* VERT [4] raises the share of provably equivalent Rust translations by checking them against a
reference, but for one language pair and small programs. We use the same idea (a reference plus a checker, never the
model, defines equivalence) with JBMC [5] and OpenJML [6], and add a differential tier because proofs reach few real
paragraphs.

*Agentic software engineering.* Multi-agent frameworks and surveys [10, 11, 14], general agent loops [8, 9, 15] and
products such as Claude Code [17] show the value of tools and decomposition, but are not migration-aware: they have no
oracle, no ordering over a call graph, and no durable knowledge base. Our contribution is the combination: a static KB,
leaf-first planning, an independent verifier gate with honest evidence levels, and an ablation of each part, in the
manner of recent agentic architecture-knowledge work [12].

# 6 Conclusion and Future Work

We presented a verification-first agentic harness that decomposes COBOL-to-Java migration into extraction, planning,
generation and validation roles under a deterministic orchestrator, so that code reaches the migrated repository only
after an independent check, and unattempted or weakly evidenced work is labelled rather than hidden. In an ablation on three
real CICS, DB2 and VSAM estates the harness migrated 75 of 91 packages, each passing QA's tests, but the effect of its knowledge base was inconsistent across estates and it cost about 26% more tokens per
program; a plain agent covered only 58% of programs on the one valid comparison, with partially broken output and no verification. The verifier itself has no false
positives on its corpus and catches 75% of planted Java bugs, below our target. The study is therefore best read as
evidence about the tests lane at scale, not yet about verified equivalence with a real model.

Future work: rerun the plain-agent baseline on GenApp and Health APIs, and add second and third repetitions; run the
verified-lane datasets (for example `cwxt-payroll`) with a real model to exercise counterexample repair and the
no-verifier arm; add a blind rating study of the migrated Java by raters who did not run the arm, scoring fidelity,
coherence, completeness, conciseness and overall quality as in the AgenticAKM user study [12]; extend the verifier to more constructs (`DIVIDE`, `REDEFINES`, automatic loop invariants);
build target profiles for Python and Go (the verifier already supports them); generate solved semantics (`PIC`
truncation, `ROUNDED`, `COMP-3`) from templates over the runtime library instead of asking the model; and route work by
difficulty, escalating from a small to a larger model on repeated failure.

# AI-Use Disclosure and Availability

*Inside the system:* the engineer, QA and curator agents use Claude Haiku 5.5 through the local Claude Code CLI in the
ablation runs, Groq-hosted models during development, and small local Ollama models for Phase 0's optional paragraph
summaries. All prompts are in the repository (`harness/prompt.py`, `migrate/`, `bench/claude_code_arm.sh`) and every model
output of the ablation runs is logged in `test/results/*/*/r1/`. *Building the system:* Claude Code was used as a coding
assistant for substantial parts of the implementation, tests and documentation (68 of 167 commits carry a Co-Authored-By
trailer; the specs and plans it worked from are in `docs/superpowers/`). Its output was checked by the unit and
end-to-end tests, lint and type checks, the independent oracles of the Phase 0 evaluation and the verifier. *This report*
was drafted with Claude Code from the repository's documents and saved run evidence; its tables are produced by
`report/fill_results.py` or copied from `docs/RESULTS.md`. Code, datasets, scripts and results:
<https://github.com/moonIsHere11/autoSE-project->.

# References

[1] M. Ali, M. Manjunath, S. Chimalakonda. X-COBOL: A dataset of COBOL repositories. arXiv:2306.04892, 2023.

[2] R. Pan et al. Lost in translation: A study of bugs introduced by large language models while translating code. In
*ICSE*, 2024.

[3] B. Roziere, M.-A. Lachaux, L. Chanussot, G. Lample. Unsupervised translation of programming languages. In *NeurIPS*,
2020.

[4] A. Z. H. Yang et al. VERT: Verified equivalent Rust transpilation with large language models as few-shot learners.
arXiv:2404.18852, 2024.

[5] L. Cordeiro, P. Kesseli, D. Kroening, P. Schrammel, M. Trtik. JBMC: A bounded model checking tool for verifying Java
bytecode. In *CAV*, 2018.

[6] D. R. Cok. OpenJML: Software verification for Java 7 using JML, OpenJDK, and Eclipse. In *F-IDE*, 2014.

[7] V. D. Blondel, J.-L. Guillaume, R. Lambiotte, E. Lefebvre. Fast unfolding of communities in large networks. *J. Stat.
Mech.*, 2008.

[8] S. Yao et al. ReAct: Synergizing reasoning and acting in language models. In *ICLR*, 2023.

[9] J. Yang et al. SWE-agent: Agent-computer interfaces enable automated software engineering. In *NeurIPS*, 2024.

[10] Q. Wu et al. AutoGen: Enabling next-gen LLM applications via multi-agent conversation. arXiv:2308.08155, 2023.

[11] N. Wadhwa et al. MASAI: Modular architecture for software-engineering AI agents. NeurIPS Workshop on Open-World
Agents, 2024.

[12] R. Dhar, K. Vaidhyanathan, V. Varma. AgenticAKM: Enroute to agentic architecture knowledge management. In *AGENT
'26*, 2026. arXiv:2602.04445.

[13] M. Weiser. Program slicing. In *ICSE*, 1981.

[14] J. He, C. Treude, D. Lo. LLM-based multi-agent systems for software engineering: Literature review, vision, and the
road ahead. *ACM TOSEM* 34(5), 2025.

[15] X. Wang et al. OpenHands: An open platform for AI software developers as generalist agents. arXiv:2407.16741, 2024.

[16] COBOLEval: an LLM benchmark for COBOL code generation, 2024.

[17] Anthropic. Claude Code (command-line agentic coding tool), documentation, 2025.
