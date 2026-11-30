# health-apis

- Origin: https://github.com/kant/summit-health-apis (IBM Summit Health z/OS Connect code pattern; the IBM "example-health-apis"
  family), `HCAZ_Source/IBMUSER.ZMOBILE.COBOL` and `.COPYLIB`
- Commit: 4f26085eb9a80b050910358eb97ab7f0ebdb93c3 (2019-06-20), fetched 2026-11-30
- License: Apache-2.0 (LICENSE copied unchanged)
- Taken: the 29 `*.cbl` programs into `cobol/` and the 9 copybooks into `copylib/`, byte for byte. Not taken: the
  `.expanded` duplicates, API definitions, Java and config files.
- Changes: none.
- What it is: a CICS + DB2 healthcare application (patients, medications, thresholds, visits) with
  REST-facing wrapper programs. 29 programs, 6,094 COBOL lines.
- Expected lanes (dry plan): 0 verified, 29 tests (EXEC CICS / EXEC SQL throughout).
