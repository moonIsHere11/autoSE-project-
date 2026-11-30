# Migration report

Input `/mnt/d/IIITH/sem5/autose/course_project/bench/repos/health-apis` -> `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/no-kb/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `f33e308c508cc749`, overlay `f33e308c508c+0`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 29: blocked 4, failed 4, merged 21 |
| Paragraphs verified | 0: proven 0 (-), bounded 0 (-), tested 0 (-), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 0/0 merged; tests (QA-written tests, no COBOL oracle): 21/29 merged |
| Module gates | m01: no verified-lane package merged, m02: no verified-lane package merged, m03: no verified-lane package merged, m04: no verified-lane package merged, m05: no verified-lane package merged |
| LLM tokens | in 2,631,477, out 664,806 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 17 | no verified-lane package merged | 0 | 0 | 0 |
| m02 | 6 | no verified-lane package merged | 0 | 0 | 0 |
| m03 | 3 | no verified-lane package merged | 0 | 0 | 0 |
| m04 | 2 | no verified-lane package merged | 0 | 0 | 0 |
| m05 | 1 | no verified-lane package merged | 0 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| HCAPDB01 | WP-HCAPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCAPDB02 | WP-HCAPDB02 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCATDB01 | WP-HCATDB01 | tests (uses EXEC SQL, uses EXEC CICS) | failed | QA tests | - | - |
| HCAVDB01 | WP-HCAVDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCAZERRS | WP-HCAZERRS | tests (uses EXEC CICS) | merged | QA tests | - | - |
| HCAZMENU | WP-HCAZMENU | tests (uses EXEC CICS) | merged | QA tests | - | - |
| HCIMDB01 | WP-HCIMDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCIPDB01 | WP-HCIPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCITDB01 | WP-HCITDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCIVDB01 | WP-HCIVDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCM1BI01 | WP-HCM1BI01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCIMDB01 | yes |
| HCM1PL01 | WP-HCM1PL01 | tests (uses EXEC CICS) | failed | QA tests | HCM1BI01, HCP1BI01 | - |
| HCMABA01 | WP-HCMABA01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCMADB01, HCMADB02 | yes |
| HCMADB01 | WP-HCMADB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCMADB02 | WP-HCMADB02 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | - | - |
| HCMAPL01 | WP-HCMAPL01 | tests (uses EXEC CICS) | merged | QA tests | HCMABA01, HCP1BI01 | yes |
| HCMRESTW | WP-HCMRESTW | tests (uses EXEC CICS) | merged | QA tests | HCM1BA01, HCM1BI01, HCM1BU01 | - |
| HCP1BA01 | WP-HCP1BA01 | tests (uses EXEC CICS) | merged | QA tests | HCAPDB01, HCAPDB02, HCAZERRS | yes |
| HCP1BI01 | WP-HCP1BI01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCIPDB01 | yes |
| HCP1PL01 | WP-HCP1PL01 | tests (uses EXEC CICS) | failed | QA tests | HCP1BA01, HCP1BI01 | - |
| HCPRESTW | WP-HCPRESTW | tests (uses EXEC CICS) | merged | QA tests | HCP1BA01, HCP1BI01, HCP1BU01 | - |
| HCT1BA01 | WP-HCT1BA01 | tests (uses EXEC CICS) | blocked | QA tests | HCATDB01, HCAZERRS | - |
| HCT1BI01 | WP-HCT1BI01 | tests (uses EXEC CICS) | merged | QA tests | HCAZERRS, HCITDB01 | yes |
| HCT1PL01 | WP-HCT1PL01 | tests (uses EXEC CICS) | blocked | QA tests | HCP1BI01, HCT1BA01, HCT1BI01 | - |
| HCTRESTW | WP-HCTRESTW | tests (uses EXEC CICS) | blocked | QA tests | HCT1BA01, HCT1BI01, HCT1BU01 | - |
| HCV1BA01 | WP-HCV1BA01 | tests (uses EXEC CICS) | merged | QA tests | HCAVDB01, HCAZERRS | yes |
| HCV1BI01 | WP-HCV1BI01 | tests (uses EXEC CICS) | failed | QA tests | HCAZERRS, HCIVDB01 | - |
| HCV1PL01 | WP-HCV1PL01 | tests (uses EXEC CICS) | blocked | QA tests | HCP1BI01, HCT1BI01, HCV1BA01, HCV1BI01 | - |
| LGUCUS01 | WP-LGUCUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |

## Counterexample-guided repair

- **WP-HCAZMENU** S-0001 (tests lane, QA test): app.endit.HcazmenuTest (exit 1): / FAIL PF3 ends the transaction with the Transaction ended text: text length: expected <24> but was <23> -> fixed, QA tests pass
- **WP-HCMAPL01** S-0001 (tests lane, QA test): app.endit.Hcmapl01Test (exit 1): / FAIL first entry: MAPFAIL on RECEIVE ends the transaction: threw java.lang.StringIndexOutOfBoundsException: offset 0, count 24, length 23 / FAIL PF3 ends the transaction with the Transaction ended text: th -> fixed, QA tests pass
- **WP-HCMRESTW** S-0001 (tests lane, QA test): app.method.HcmrestwTest (exit 1): / FAIL root medication 1: expected true / FAIL GET two medications: links HCM1BI01, writes root and TSQ: root medication 2: expected true -> fixed, QA tests pass

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-HCATDB01 | failed | attempts_exhausted after 3 submission(s) |
| WP-HCT1BA01 | blocked | callee package(s) not merged: WP-HCATDB01 |
| WP-HCV1BI01 | failed | max_steps after 2 submission(s) |
| WP-HCTRESTW | blocked | callee package(s) not merged: WP-HCT1BA01 |
| WP-HCM1PL01 | failed | attempts_exhausted after 3 submission(s) |
| WP-HCP1PL01 | failed | max_steps after 2 submission(s) |
| WP-HCT1PL01 | blocked | callee package(s) not merged: WP-HCT1BA01 |
| WP-HCV1PL01 | blocked | callee package(s) not merged: WP-HCV1BI01 |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 0 (none)

Run state: `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/no-kb/r1/state.json`; events: `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/no-kb/r1/runs/events.jsonl`; evidence per package: `/mnt/d/IIITH/sem5/autose/course_project/out/ablation/health-apis/no-kb/r1/migrated/verification`.
