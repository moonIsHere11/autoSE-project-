# cwxt-payroll: provenance

| | |
|---|---|
| Dataset | **X-COBOL: A Dataset of COBOL Repositories** (Ali, Manjunath, Chimalakonda; arXiv 2306.04892), Zenodo record 7968845, version 1, published 2023-05-23, doi [10.5281/zenodo.7968845](https://doi.org/10.5281/zenodo.7968845), dataset licence CC BY 4.0 |
| Dataset file | `X-COBOL.zip` (md5 `1a05a95e5320bde93fadcecea4c1926a`), folder `X-COBOL/COBOL_Files/bmcsoftware_vscode-ispw/` |
| Original repository | https://github.com/bmcsoftware/vscode-ispw (BMC Compuware's ISPW VS Code extension). **The repository has since been deleted from GitHub** (HTTP 404 on 2026-11-30; not in Software Heritage), so the X-COBOL snapshot is the only available copy. No commit hash is recorded by X-COBOL; the snapshot was taken before 2023-05-23 (X-COBOL metadata gives last push 2021-03-19). |
| Licence | **MIT**, as recorded for this repository in the dataset's own metadata (`Information_Of_Repo.xlsx`, sheets 1-3: "MIT License", https://api.github.com/licenses/mit). The source files themselves carry Compuware copyright banners. |
| Fetched | 2026-11-30 |
| What it is | The Compuware Xpediter/TSO training program: a batch employee-compensation and regional-sales report. `CWXTCOB` (main batch program, takes a JCL PARM through `PROCEDURE DIVISION USING PARMINFO`) reads the 80-byte employee file `EMPFILE`, writes the report `RPTFILE`, and statically CALLs `CWXTSUBC` (sales commission) and `CWXTDATE` (end-of-month / years-of-service). Shared record layout in copybook `EMPWORK.cpy` (COMP-3, REDEFINES, 88-levels). |

## Files (subset of the snapshot folder)

The snapshot folder holds the test fixtures of the extension: 35 COBOL files in several unrelated families
(CWXT*, its near-duplicate variants CWBW* and CWKT*, a DB2 variant CWKTDB2X, IMS programs DFSIVA34/DFSIVP34/
IB4OP01, and ten copy-pasted TPROGnn/TSUBRnn pairs). We staged one self-contained application, the CWXT family:

| File | sha256 of the X-COBOL file | Staged |
|---|---|---|
| `CWXTCOB.cbl`  | `340a79653e0274d3fdf15129f01e79b38646190aeab8ac44a28b1a02017b37bf` | unchanged |
| `CWXTSUBC.cbl` | `4c80b1be60604e8afdc9cfb14c692d0f23367db6dc7a94bf39fb3bd0dd376cf0` | unchanged |
| `CWXTDATE.cbl` | `723a53fb9b1b89e5f77968399b19485e152772d9000309b412ae811e553305d4` | unchanged |
| `EMPWORK.cpy`  | `de999a672540d8a3af07221007e4fc7f0d6dcc0577342d43602b3f8a0aeadb54` | **one line changed** (below); new sha256 `f3bf68f46ee2b11c894ac5b3cfa5909f4be41bde9348d878866ae1e9d90a8036` |

Line endings (CRLF) and the missing final newline are kept as published.

## Changes

1. **Subset.** Only the four CWXT files above were taken from the folder (the rest are other applications or
   duplicates; see `bench/repos/README.md`). Nothing was added.
2. **`EMPWORK.cpy` line 33:** `WA-MGMT-EMPLOYEE-DATA REDEFINES WA-SALES-EMPLOYEE-DATA.` became
   `WA-MGMT-EMPLOYEE-DATA REDEFINES WA-HOURLY-EMPLOYEE-DATA.`
   The original redefines an item that is itself a REDEFINES; IBM Enterprise COBOL accepts that, GnuCOBOL 3.2
   (`-std=default`) rejects it (`error: 'WA-SALES-EMPLOYEE-DATA' is not the original definition`), so neither
   `CWXTCOB` nor anything linked with it compiled. Both items start at the same offset (all three variants are
   13 bytes at the same position), so the storage layout and the program's behaviour are unchanged.
