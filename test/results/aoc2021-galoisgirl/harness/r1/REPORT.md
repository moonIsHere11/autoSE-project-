# Migration report

Input `/home/mohit/Acads/sem_5/autose/autoSE-project-/.claude/worktrees/bench-medium-haiku/bench/repos/aoc2021-galoisgirl` -> `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/aoc2021-galoisgirl/harness/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `7392f54f3f0d0e45`, overlay `7392f54f3f0d+0`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 8: failed 1, merged 7 |
| Paragraphs verified | 37: proven 0 (0%), bounded 0 (0%), tested 37 (100%), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 3 (3 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 7/8 merged; tests (QA-written tests, no COBOL oracle): 0/0 merged |
| Module gates | m01: green, m02: green, m03: green, m04: green, m05: green, m06: green |
| LLM tokens | in 621,758, out 198,429 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 2 | green (partial) | 0 | 0 | 3 |
| m02 | 2 | green | 0 | 0 | 18 |
| m03 | 1 | green | 0 | 0 | 3 |
| m04 | 1 | green | 0 | 0 | 3 |
| m05 | 1 | green | 0 | 0 | 4 |
| m06 | 1 | green | 0 | 0 | 6 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| AOC-2021-01-1 | WP-AOC-2021-01-1 | verified | merged | 0/0/3 | - | - |
| AOC-2021-01-2 | WP-AOC-2021-01-2 | verified | failed | 0/0/0 | - | - |
| AOC-2021-02-1 | WP-AOC-2021-02-1 | verified | merged | 0/0/3 | - | - |
| AOC-2021-02-2 | WP-AOC-2021-02-2 | verified | merged | 0/0/3 | - | - |
| AOC-2021-03-1 | WP-AOC-2021-03-1 | verified | merged | 0/0/4 | - | - |
| AOC-2021-03-2 | WP-AOC-2021-03-2 | verified | merged | 0/0/6 | - | - |
| AOC-2021-04-1 | WP-AOC-2021-04-1 | verified | merged | 0/0/9 | - | - |
| AOC-2021-04-2 | WP-AOC-2021-04-2 | verified | merged | 0/0/9 | - | - |

## Counterexample-guided repair

- **WP-AOC-2021-01-1** S-0001: VALUE_MISMATCH stdout:d01a.cob:28:WS-NUM.  Field WS-NUM PIC 9(4) -> wsNum:long. (same failure affects 3 units: 001-MAIN, 002-READ, 003-PROCESS-RECORD)  
  inputs `{'d01.input': '12 record(s)', 'INPUTRECORD': 'BQB'}` expected `{'WS-NUM': '0002'}` actual `{'WS-NUM': '0000'}` -> fixed and re-verified
- **WP-AOC-2021-01-1** S-0002: VALUE_MISMATCH stdout:d01a.cob:28:WS-NUM. likely WS-NUM (9(4)): truncated where COBOL ROUNDED rounds half away from zero (or vice versa) Field WS-NUM PIC 9(4) -> wsNum:long. (same failure affects 3 un  
  inputs `{'d01.input': '2 record(s)', 'INPUTRECORD': '2FC'}` expected `{'WS-NUM': '0001'}` actual `{'WS-NUM': '0000'}` -> fixed and re-verified
- **WP-AOC-2021-04-1** S-0001: TARGET_CRASH java.lang.ArrayIndexOutOfBoundsException. likely the target throws (java.lang.ArrayIndexOutOfBoundsException) where COBOL continues (same failure affects 9 units: 001-MAIN, 002-READ, 003-  
  inputs `{'d04.input': '1 record(s)', 'INPUTRECORD': 'A'}` expected `{}` actual `{}` -> fixed and re-verified

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-AOC-2021-01-2 | failed | attempts_exhausted after 3 submission(s) |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 1 (for_human 1)
  - F-0001 [for_human] verifier_gap WP-AOC-2021-01-2 S-0001: The RED verdict points to a counterexample case directory (cases/AOC-2021-01-2/case_2badad58a724bd2c) that is not readable via read_project or list_project, and d01.input is not readable via read_sour (verifier gaps are reviewed by a human)

Run state: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/aoc2021-galoisgirl/harness/r1/state.json`; events: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/aoc2021-galoisgirl/harness/r1/runs/events.jsonl`; evidence per package: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/aoc2021-galoisgirl/harness/r1/migrated/verification`.
