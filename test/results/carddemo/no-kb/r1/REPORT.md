# Migration report

Input `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/bench/repos/carddemo` -> `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/no-kb/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `d64cce869b87f29e`, overlay `d64cce869b87+0`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 31: failed 11, merged 20 |
| Paragraphs verified | 0: proven 0 (-), bounded 0 (-), tested 0 (-), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 0/0 merged; tests (QA-written tests, no COBOL oracle): 20/31 merged |
| Module gates | m01: no verified-lane package merged, m02: no verified-lane package merged, m03: no verified-lane package merged, m04: no verified-lane package merged, m05: no verified-lane package merged |
| LLM tokens | in 6,170,213, out 800,732 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 12 | no verified-lane package merged | 0 | 0 | 0 |
| m02 | 12 | no verified-lane package merged | 0 | 0 | 0 |
| m03 | 5 | no verified-lane package merged | 0 | 0 | 0 |
| m04 | 1 | no verified-lane package merged | 0 | 0 | 0 |
| m05 | 1 | no verified-lane package merged | 0 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| CBACT01C | WP-CBACT01C | tests (uses indexed files) | failed | QA tests | CEE3ABD, COBDATFT | - |
| CBACT02C | WP-CBACT02C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBACT03C | WP-CBACT03C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBACT04C | WP-CBACT04C | tests (uses indexed files) | failed | QA tests | CEE3ABD | - |
| CBCUS01C | WP-CBCUS01C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBEXPORT | WP-CBEXPORT | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBIMPORT | WP-CBIMPORT | tests (uses indexed files) | failed | QA tests | CEE3ABD | - |
| CBSTM03A | WP-CBSTM03A | tests (calls CEE3ABD, which is not in the estate) | failed | QA tests | CBSTM03B, CEE3ABD | - |
| CBSTM03B | WP-CBSTM03B | tests (uses indexed files) | merged | QA tests | - | - |
| CBTRN01C | WP-CBTRN01C | tests (uses indexed files) | failed | QA tests | CEE3ABD | - |
| CBTRN02C | WP-CBTRN02C | tests (uses indexed files) | merged | QA tests | CEE3ABD | - |
| CBTRN03C | WP-CBTRN03C | tests (uses indexed files) | failed | QA tests | CEE3ABD | - |
| COACTUPC | WP-COACTUPC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COACTVWC | WP-COACTVWC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COADM01C | WP-COADM01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COBIL00C | WP-COBIL00C | tests (uses EXEC CICS) | failed | QA tests | - | - |
| COBSWAIT | WP-COBSWAIT | tests (calls MVSWAIT, which is not in the estate) | merged | QA tests | MVSWAIT | - |
| COCRDLIC | WP-COCRDLIC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COCRDSLC | WP-COCRDSLC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COCRDUPC | WP-COCRDUPC | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COMEN01C | WP-COMEN01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| CORPT00C | WP-CORPT00C | tests (uses EXEC CICS) | failed | QA tests | CSUTLDTC | - |
| COSGN00C | WP-COSGN00C | tests (uses EXEC CICS) | failed | QA tests | COADM01C, COMEN01C | - |
| COTRN00C | WP-COTRN00C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COTRN01C | WP-COTRN01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COTRN02C | WP-COTRN02C | tests (uses EXEC CICS) | failed | QA tests | CSUTLDTC | - |
| COUSR00C | WP-COUSR00C | tests (uses EXEC CICS) | failed | QA tests | - | - |
| COUSR01C | WP-COUSR01C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COUSR02C | WP-COUSR02C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| COUSR03C | WP-COUSR03C | tests (uses EXEC CICS) | merged | QA tests | - | - |
| CSUTLDTC | WP-CSUTLDTC | tests (calls CEEDAYS, which is not in the estate) | merged | QA tests | CEEDAYS | - |

## Counterexample-guided repair

- **WP-COTRN00C** S-0001 (tests lane, QA test): app.screen.Cotrn00cTest (exit 1): / Exception in thread "main" java.lang.NumberFormatException: For input string: "" / 	at java.base/java.lang.NumberFormatException.forInputString(NumberFormatException.java:67) -> fixed, QA tests pass

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-CBACT01C | failed | max_steps after 1 submission(s) |
| WP-CBACT04C | failed | gave_up after 1 submission(s) |
| WP-CBIMPORT | failed | attempts_exhausted after 3 submission(s) |
| WP-CBTRN01C | failed | max_steps after 2 submission(s) |
| WP-CBTRN03C | failed | gave_up after 1 submission(s) |
| WP-COBIL00C | failed | max_steps after 0 submission(s) |
| WP-CORPT00C | failed | max_steps after 1 submission(s) |
| WP-COSGN00C | failed | max_steps after 1 submission(s) |
| WP-COTRN02C | failed | max_steps after 1 submission(s) |
| WP-COUSR00C | failed | gave_up after 0 submission(s) |
| WP-CBSTM03A | failed | max_steps after 2 submission(s) |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 0 (none)

Run state: `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/no-kb/r1/state.json`; events: `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/no-kb/r1/runs/events.jsonl`; evidence per package: `/home/aytidava/Courses/AutoSE/CourseProject/autoSE-project-/out/ablation/carddemo/no-kb/r1/migrated/verification`.
