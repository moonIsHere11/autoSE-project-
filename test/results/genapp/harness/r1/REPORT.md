# Migration report

Input `/home/mohit/Acads/sem_5/autose/autoSE-project-/.claude/worktrees/bench-medium-haiku/bench/repos/genapp` -> `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/harness/r1/migrated` (branch `main`: verified code only). Target java 17. LLM `claudecode:claude-haiku-5-5`.
KB `c5ebf4e395cc2848`, overlay `c5ebf4e395cc+6.278f51df`. Gate tier `bounded`.

## Summary

| | |
| --- | --- |
| Work packages | 31: failed 6, merged 25 |
| Paragraphs verified | 0: proven 0 (-), bounded 0 (-), tested 0 (-), unchecked 0 |
| Repair rounds (red submission with a counterexample, then fixed) | 0 (0 distinct failure signatures) |
| Lanes | verified (against GnuCOBOL): 0/0 merged; tests (QA-written tests, no COBOL oracle): 25/31 merged |
| Module gates | m01: no verified-lane package merged, m02: no verified-lane package merged, m03: no verified-lane package merged, m04: no verified-lane package merged, m05: nothing merged, m06: nothing merged |
| LLM tokens | in 5,907,301, out 1,015,405 |

## What the levels mean

- **proven**: equal to the COBOL for every input of the paragraph's domain (exhaustive, complete bounded model checking, or deductive contracts).
- **bounded**: JBMC proved the Java method equal to the COBOL paragraph for every value the PIC clauses allow, with loops unrolled to a bound.
- **tested**: differential testing against GnuCOBOL on generated inputs (boundaries, rounding cases, random); no proof was possible (I/O, division, strings, ... -- the reason is listed per paragraph in `ledger.json`). Testing is evidence, not proof.
- A program is **composed** when every program it CALLs was verified first and its own tests ran against those verified callees on both sides (the COBOL oracle links the real callees).
- **tests lane**: the verifier cannot run the program (EXEC SQL, EXEC CICS, VSAM, SORT, a callee outside the estate, ...). QA wrote a ports contract and tests before the code existed; the code passed them. That is weaker evidence than any level above: the expected values are QA's reading of the COBOL, not the COBOL's own output.

## Modules

| module | packages | gate | proven | bounded | tested |
| --- | --- | --- | --- | --- | --- |
| m01 | 15 | no verified-lane package merged | 0 | 0 | 0 |
| m02 | 11 | no verified-lane package merged | 0 | 0 | 0 |
| m03 | 2 | no verified-lane package merged | 0 | 0 | 0 |
| m04 | 1 | no verified-lane package merged | 0 | 0 | 0 |
| m05 | 1 | nothing merged | 0 | 0 | 0 |
| m06 | 1 | nothing merged | 0 | 0 | 0 |

## Programs

| program | package | lane | status | proven/bounded/tested | calls | composed |
| --- | --- | --- | --- | --- | --- | --- |
| LGACDB01 | WP-LGACDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGACDB02 | WP-LGACDB02 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGACUS01 | WP-LGACUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGACVS01 | WP-LGACVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGAPDB01 | WP-LGAPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGAPOL01 | WP-LGAPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGAPVS01 | WP-LGAPVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGASTAT1 | WP-LGASTAT1 | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGDPDB01 | WP-LGDPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | failed | QA tests | LGSTSQ | - |
| LGDPOL01 | WP-LGDPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGDPVS01 | WP-LGDPVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGICDB01 | WP-LGICDB01 | tests (uses EXEC SQL, uses EXEC CICS) | failed | QA tests | LGSTSQ | - |
| LGICUS01 | WP-LGICUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGICVS01 | WP-LGICVS01 | tests (uses EXEC CICS) | failed | QA tests | - | - |
| LGIPDB01 | WP-LGIPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGIPOL01 | WP-LGIPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGIPVS01 | WP-LGIPVS01 | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGSETUP | WP-LGSETUP | tests (uses EXEC CICS) | merged | QA tests | - | - |
| LGSTSQ | WP-LGSTSQ | tests (uses EXEC CICS) | failed | QA tests | - | - |
| LGTESTC1 | WP-LGTESTC1 | tests (uses EXEC CICS) | merged | QA tests | LGACUS01, LGICUS01, LGUCUS01 | yes |
| LGTESTP1 | WP-LGTESTP1 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01, LGUPOL01 | yes |
| LGTESTP2 | WP-LGTESTP2 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01, LGUPOL01 | yes |
| LGTESTP3 | WP-LGTESTP3 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01, LGUPOL01 | yes |
| LGTESTP4 | WP-LGTESTP4 | tests (uses EXEC CICS) | merged | QA tests | LGAPOL01, LGDPOL01, LGIPOL01 | yes |
| LGUCDB01 | WP-LGUCDB01 | tests (uses EXEC SQL, uses EXEC CICS) | failed | QA tests | LGSTSQ | - |
| LGUCUS01 | WP-LGUCUS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGUCVS01 | WP-LGUCVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGUPDB01 | WP-LGUPDB01 | tests (uses EXEC SQL, uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGUPOL01 | WP-LGUPOL01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGUPVS01 | WP-LGUPVS01 | tests (uses EXEC CICS) | merged | QA tests | LGSTSQ | - |
| LGWEBST5 | WP-LGWEBST5 | tests (uses EXEC CICS) | failed | QA tests | - | - |

## Counterexample-guided repair

- **WP-LGTESTP3** S-0001 (tests lane, QA test): app.menu.Lgtestp3Test (exit 1): / FAIL PF3 ends the transaction with the 'Transaction ended' text and a plain RETURN: end text length: expected <24> but was <23> / FAIL MAPFAIL on RECEIVE ends the transaction the same way as PF3: end text l -> fixed, QA tests pass
- **WP-LGAPDB01** S-0001 (tests lane, QA test): app.db2.Lgapdb01Test (exit 1): / FAIL cics links: expected <[LGSTSQ:87]> but was <[]> / FAIL no commarea writes the error message to LGSTSQ and abends LGCA: threw java.lang.IndexOutOfBoundsException: Index 0 out of bounds for length 0 / FAI -> fixed, QA tests pass
- **WP-LGIPDB01** S-0001 (tests lane, QA test): app.db2.Lgipdb01Test (exit 1): / FAIL commercial OPEN failure -> rc 89, no fetch: expected true -> fixed, QA tests pass

## Not merged

| package | status | reason |
| --- | --- | --- |
| WP-LGDPDB01 | failed | max_steps after 1 submission(s) |
| WP-LGICDB01 | failed | attempts_exhausted after 3 submission(s) |
| WP-LGUCDB01 | failed | attempts_exhausted after 3 submission(s) |
| WP-LGICVS01 | failed | max_steps after 1 submission(s) |
| WP-LGSTSQ | failed | max_steps after 2 submission(s) |
| WP-LGWEBST5 | failed | gave_up after 1 submission(s) |

## Knowledge base during the run

- Team notes: 0
- Agent findings: 20 (accepted 6, rejected 6, for_human 8)
  - F-0001 [accepted] missing_fact LGSTSQ: Brief lists app.lgstsq.Lgstsq as a verified callee on main, but src/main/java/app/lgstsq/Lgstsq.java is absent (only package-info.java exists). LGACVS01 reaches LGSTSQ only through EXEC CICS LINK, so 
  - F-0002 [rejected] missing_fact LGDPOL01 -> LGSTSQ: Brief says LGSTSQ is on main as app.lgstsq.Lgstsq, but read_project reports no such file at src/main/java/app/lgstsq/Lgstsq.java. LGDPOL01 reaches LGSTSQ only through EXEC CICS LINK, which the QA Cics (evidence not found: unit:LGDPOL01.WRITE-ERROR-MESSAGE)
  - F-0003 [for_human] verifier_gap WP-LGTESTP3: Brief lists LGIPOL01 at src/main/java/app/db2/Lgipol01.java and LGUPOL01 at src/main/java/app/menu/Lgupol01.java as merged on main, but read_project reports neither exists. LGTESTP3 reaches them only  (verifier gaps are reviewed by a human)
  - F-0004 [for_human] verifier_gap LGTESTC1 callees: Callee classes app.db2.Lgacus01, app.db2.Lgicus01 and app.menu.Lgucus01 are not on main (list_project shows only app/menu Lgacvs01, Lgapol01, Lgastat1). LGTESTC1 reaches them only through the CICS LIN (verifier gaps are reviewed by a human)
  - F-0005 [accepted] missing_fact LGSTSQ: The brief says to import app.lgstsq.Lgstsq, but src/main/java/app/lgstsq/ contains only package-info.java and no Lgstsq.java is on main. LGUPOL01 reaches LGSTSQ only through EXEC CICS LINK, which the 
  - F-0006 [accepted] missing_fact app.lgstsq.Lgstsq (LGSTSQ): Brief says LGSTSQ is verified and merged at src/main/java/app/lgstsq/Lgstsq.java, but that file does not exist on main. list_project shows only src/main/java/app/lgstsq/package-info.java, so Lgucvs01 
  - F-0007 [rejected] missing_fact LGSTSQ: Brief says app.lgstsq.Lgstsq is on main at src/main/java/app/lgstsq/Lgstsq.java, but that file is absent (list_project shows only package-info.java under app/lgstsq). LGACDB01 reaches LGSTSQ only via  (evidence not found: src:src/main/java/app/db2/Lgacdb01Ports.java:70)
  - F-0008 [accepted] missing_fact LGSTSQ: Callee app.lgstsq.Lgstsq is not on main; src/main/java/app/lgstsq has only package-info.java. Production StdCics.link therefore writes the LINK payload to stderr instead of calling Lgstsq.call. Needs 
  - F-0009 [rejected] missing_fact LGSTSQ: app.lgstsq.Lgstsq is not on main (list_project shows only package-info.java under app/lgstsq). LGAPDB01 reaches LGSTSQ through EXEC CICS LINK PROGRAM('LGSTSQ'), which the Lgapdb01Ports.Cics.link port  (evidence not found: src:src/main/java/app/db2/Lgapdb01Ports.java:94)
  - F-0010 [accepted] missing_fact LGSTSQ: Callee LGSTSQ (app.lgstsq.Lgstsq) is listed as merged on main, but src/main/java/app/lgstsq/ contains only package-info.java. LGICDB01 reaches it only through EXEC CICS LINK, mediated by the Cics port
  - F-0011 [for_human] verifier_gap app.db2.Lgicdb01Test.noCommarea (test_dispute): Test expects EM-CUSNUM blank after MOVE ' NO COMMAREA RECEIVED' TO EM-VARIABLE. EM-VARIABLE is a group of 47 bytes (EM-CUSNUM at offset 6, length 10). A group MOVE of an alphanumeric literal left-just (verifier gaps are reviewed by a human)
  - F-0012 [for_human] verifier_gap Lgdpdb01Test.noCommarea: Test expects EM-VARIABLE (offset 24, length 63) to be ' NO COMMAREA RECEIVED' padded with spaces, so bytes 81-86 (EM-SQLRC) must be spaces. In COBOL the no-commarea path runs PERFORM WRITE-ERROR-MESSA (verifier gaps are reviewed by a human)
  - F-0013 [for_human] verifier_gap Lgdpdb01Test.noCommarea: Submission S-0001 RED. Actual EM-VARIABLE text ends '+00000' (EM-SQLRC, bytes 81-86); test expects spaces. COBOL MOVE SQLCODE TO EM-SQLRC (src:214) runs in WRITE-ERROR-MESSAGE before the LINK on the n (verifier gaps are reviewed by a human)
  - F-0014 [for_human] verifier_gap app.db2.Lgicdb01Test.noCommarea (F-0011 correction): Correction to F-0011. EM-CUSNUM is data offset 30 (EM-VARIABLE starts at 24, EM-CUSNUM at +6, 10 bytes). After MOVE ' NO COMMAREA RECEIVED' TO EM-VARIABLE, those bytes hold literal chars 7-16 = 'MMARE (verifier gaps are reviewed by a human)
  - F-0015 [accepted] missing_fact LGSTSQ: Brief says app.lgstsq.Lgstsq is verified and merged on main, but src/main/java/app/lgstsq/Lgstsq.java is absent; only package-info.java exists. LGUCDB01 reaches LGSTSQ only through the Cics port, so t
  - F-0016 [rejected] wrong_fact test:Lgucdb01Test.noCommarea: Test expects EM-CUSNUM (offset 30, len 10) and EM-SQLREQ (offset 40, len 16) to be blank on the no-commarea path. COBOL line 118 does MOVE ' NO COMMAREA RECEIVED' TO EM-VARIABLE, an alphanumeric group (evidence not found: src:src/test/java/app/db2/Lgucdb01Test.java:133, src:src/test/java/app/db2/Lgucdb01Test.java:134)
  - F-0017 [rejected] wrong_fact test:Lgucdb01Test.noCommarea: Lines 132-134 are mutually inconsistent. Line 132 expects get(data,24,21) == ' NO COMMAREA RECEIVED', which is the group MOVE of COBOL line 118 filling EM-VARIABLE from offset 24. The same move necess (evidence not found: src:src/test/java/app/db2/Lgucdb01Test.java:132, src:src/test/java/app/db2/Lgucdb01Test.java:133, src:src/test/java/app/db2/Lgucdb01Test.java:134)
  - F-0018 [for_human] verifier_gap app.cust.Lgicvs01Test: COBOL lines 123-124 do `Move 0001000001 to WS-Cust-Low` / `WS-Cust-High`. WS-Cust-Low and WS-Cust-High are PIC S9(10), so the literal 0001000001 is the value 1000001, not 1. The test expects defaults  (verifier gaps are reviewed by a human)
  - F-0019 [for_human] verifier_gap app.lgstsq.LgstsqTest FakeCics.receive: Test dispute (kind test_dispute was rejected; filed as verifier_gap). FakeCics.receive writes recvData at offset 0 of the 79-byte WS-RECV buffer. In COBOL, RECEIVE INTO(WS-RECV) places the payload fro (verifier gaps are reviewed by a human)
  - F-0020 [rejected] wrong_fact app.lgstsq.LgstsqTest receive-path expectations (tests 1, 2, 6, 7): Under COBOL RECEIVE INTO(WS-RECV), the payload starts at byte 0 of WS-RECV, so 'HELLO' lands in WS-RECV-TRANID (bytes 0-4) and WS-RECV-DATA (bytes 5-78) is spaces; MAINLINE line 78 then moves spaces t (evidence not found: src:src/test/java/app/lgstsq/LgstsqTest.java:92-97, src:src/test/java/app/lgstsq/LgstsqTest.java:138-144, src:src/lgstsq.cbl:21-22, src:src/main/java/app/lgstsq/Lgstsq.java:mainline receive branch)

Run state: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/harness/r1/state.json`; events: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/harness/r1/runs/events.jsonl`; evidence per package: `/home/mohit/Acads/sem_5/autose/autoSE-project-/out/ablation/genapp/harness/r1/migrated/verification`.
