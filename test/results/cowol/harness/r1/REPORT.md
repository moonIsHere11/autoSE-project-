# Migration report

Input `/home/mohit/Acads/sem_5/autose/autoSE-project-/.claude/worktrees/bench-medium-haiku/bench/repos/cowol` -> `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/harness/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `41e673ea2b6e3b7b`, overlay `41e673ea2b6e+0`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 4: failed 1, merged 3 |
| Paragraphs verified | 3: proven 1 (33%), bounded 0 (0%), tested 2 (67%), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 3/4 merged; tests (QA-written tests, no COBOL oracle): 0/0 merged |
| Module gates | m01: green, m02: green |
| LLM tokens | in 134,536, out 27,171 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 3 | green (partial) | 0 | 0 | 2 |
| m02 | 1 | green | 1 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| FIZZBUZZ | WP-FIZZBUZZ | verified | merged | 1/0/0 | - | - |
| HELLOCBL | WP-HELLOCBL | verified | merged | 0/0/1 | - | - |
| HELLOTSO | WP-HELLOTSO | verified | merged | 0/0/1 | - | - |
| TOPACCTS | WP-TOPACCTS | verified | failed | 0/0/0 | - | - |

## Counterexample-guided repair

- No counterexamples: every package was green on its first submission.

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-TOPACCTS | failed | max_steps after 1 submission(s) |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 4 (for_human 4)
  - F-0001 [for_human] verifier_gap HELLOCBL T1 report: Submissions S-0001 and S-0002 both returned T1 FAIL for HELLOCBL.(MAIN), but reports/S-0001/artifacts/verifier/report.json and reports/S-0002/artifacts/verifier/report.json are not in the repository,  (verifier gaps are reviewed by a human)
  - F-0002 [for_human] verifier_gap TOPACCTS.CURRENT-DATE-DATA: COBOL line 68 MOVEs FUNCTION CURRENT-DATE (wall clock) into CURRENT-DATE-DATA, which feeds the 'PREPARED FOR PAT STANARD ON' header (lines 70-72). Java cannot read the clock, so the header date can di (verifier gaps are reviewed by a human)
  - F-0003 [for_human] verifier_gap WP-TOPACCTS S-0001: T1 failed for TOPACCTS (MAIN), but reports/S-0001/artifacts/verifier/report.json is not in the repo and list_project shows no reports directory. The counterexample is unavailable. The COBOL header at  (verifier gaps are reviewed by a human)
  - F-0004 [for_human] verifier_gap WP-TOPACCTS S-0001 decision needed: Options for the run-date header (topaccts.cob:68-72): (a) the verifier injects one fixed CURRENT-DATE value into both the GnuCOBOL run and the Java run, and tells me the value; (b) the verifier masks  (verifier gaps are reviewed by a human)

Run state: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/harness/r1/state.json`; events: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/harness/r1/runs/events.jsonl`; evidence per package: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/harness/r1/migrated/verification`.
