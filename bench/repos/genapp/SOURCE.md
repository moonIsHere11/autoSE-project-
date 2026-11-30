# genapp

- Origin: https://github.com/cicsdev/cics-genapp (IBM CICS GenApp), `base/src`
- Commit: f6f3f4b2580d31b7d8dcc31ce3e3676f4cceaaaa (2026-07-10), fetched 2026-11-30; the sample itself dates from 2011 and is
  human-written
- License: EPL-2.0 (LICENSE copied unchanged)
- Taken: all of `base/src` (31 programs, 13 copybooks, `ssmap.bms`, README) byte for byte, except `linkparm.txt` (a
  build note, not source).
- Changes: none.
- What it is: IBM's General Insurance Application: customer / policy (motor, endowment, house, commercial) add,
  inquire, update and delete transactions in CICS with DB2 and VSAM backing, plus a terminal front end and
  batch-ish set-up programs. 31 programs, 8,982 COBOL lines.
- Expected lanes (dry plan): 0 verified, 31 tests (EXEC CICS / EXEC SQL throughout).
