# Migration report

Input `/home/mohit/Acads/sem_5/autose/autoSE-project-/.claude/worktrees/bench-medium-haiku/bench/repos/cowol` -> `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/no-verifier/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `41e673ea2b6e3b7b`, overlay `41e673ea2b6e+0`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 4: merged 4 |
| Paragraphs verified | 0: proven 0 (-), bounded 0 (-), tested 0 (-), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 4/4 merged; tests (QA-written tests, no COBOL oracle): 0/0 merged |
| Module gates | m01: not run, m02: not run |
| LLM tokens | in 83,401, out 32,294 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 3 | not run | 0 | 0 | 0 |
| m02 | 1 | not run | 0 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| FIZZBUZZ | WP-FIZZBUZZ | verified | merged | 0/0/0 | - | - |
| HELLOCBL | WP-HELLOCBL | verified | merged | 0/0/0 | - | - |
| HELLOTSO | WP-HELLOTSO | verified | merged | 0/0/0 | - | - |
| TOPACCTS | WP-TOPACCTS | verified | merged | 0/0/0 | - | - |

## Counterexample-guided repair

- No counterexamples: every package was green on its first submission.

## Knowledge base during the run

- Team notes: 0
- Agent findings: 1 (for_human 1)
  - F-0001 [for_human] verifier_gap TOPACCTS.(MAIN) FUNCTION CURRENT-DATE: TOPACCTS uses FUNCTION CURRENT-DATE (wall clock), which is forbidden in Java. docs/RUNTIME_API.md is missing from the repo, so no sanctioned date source was found. The translation sets CURRENT-YEAR/MO (verifier gaps are reviewed by a human)

Run state: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/no-verifier/r1/state.json`; events: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/no-verifier/r1/runs/events.jsonl`; evidence per package: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/cowol/no-verifier/r1/migrated/verification`.
