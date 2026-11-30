# destiny-auto-parts

- Origin: https://github.com/Jonscobolcrew/Destiny-Auto-Parts
- Commit: 3e01850e7dafbb84445f843b66cf74a27a0be093 (2020-10-02), fetched 2026-11-30
- License: BSD-3-Clause (LICENSE copied unchanged)
- Taken: `CODE/*.cbl` (6 programs), `copybooks/*` (8, named `.cbl` upstream), `JCL/*`. Not taken: docs, sample data, IDE files.
- Changes: none (byte for byte).
- What it is: a team final exam for an Enterprise COBOL course: a parts / suppliers / addresses / purchase-order
  validation batch (`FINALEX` main calling `PARTEDIT`, `SUPPEDIT`, `ADDREDIT`, `POEDIT`, `FINALRPT`).
- Expected lanes (dry plan): 3 verified, 3 tests (`POEDIT`, `SUPPEDIT` call the LE service `CEEDAYS`; `FINALEX` calls them).
