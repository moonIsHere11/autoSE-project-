# carddemo

- Origin: https://github.com/aws-samples/aws-mainframe-modernization-carddemo
- Commit: 59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e (2025-10-16), fetched 2026-11-30
- License: Apache-2.0 (LICENSE copied unchanged)
- Taken: the core application only (`app/cbl`, `app/cpy`, `app/cpy-bms`, `app/bms`, `app/jcl`, `app/asm`), byte for
  byte, directory structure kept. Not taken: the optional add-on modules (`app-authorization-ims-db2-mq`,
  `app-transaction-type-db2`, `app-vsam-mq`), sample data, CSD/catalog/scheduler definitions.
- Changes: none.
- What it is: AWS's reference mainframe credit-card application for modernization work: 13 batch programs
  (VSAM KSDS files, one subprogram chain), 18 CICS online programs with BMS maps, shared record copybooks, JCL.
