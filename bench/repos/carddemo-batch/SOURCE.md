# carddemo-batch

- Origin: a subset of `bench/repos/carddemo` (AWS CardDemo, https://github.com/aws-samples/aws-mainframe-modernization-carddemo,
  commit 59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e), Apache-2.0 (LICENSE copied unchanged)
- Taken: the card-transaction batch path, byte for byte: `cbl/` CBTRN01C, CBTRN02C, CBTRN03C, CBACT04C, CSUTLDTC;
  the 11 copybooks they COPY (`cpy/CVACT01Y`..); `jcl/` INTCALC, POSTTRAN, TRANREPT.
- Changes: none.
- What it is: daily transaction verification, posting (with rejects), the transaction report and interest
  calculation over VSAM KSDS files, plus the date-validation subprogram that calls `CEEDAYS`.
- Expected lanes (dry plan): 0 verified, 5 tests (VSAM / `CEEDAYS`). A tests-lane-only estate.
