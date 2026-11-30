# cowol: provenance

| | |
|---|---|
| Dataset | **X-COBOL** (Ali, Manjunath, Chimalakonda; arXiv 2306.04892), Zenodo doi [10.5281/zenodo.7968845](https://doi.org/10.5281/zenodo.7968845), v1 2023-05-23, CC BY 4.0. Folder `COBOL_Files/MayCXC_COWOL/` (metadata licence "BSD 3-Clause"). |
| Original repository | https://github.com/MayCXC/COWOL (COBOL programs and JCL written for IBM's Master the Mainframe 2020 contest, plus Ansible scripts to submit them to z/OS) |
| Commit | `e42189a3f4942918da13312d776bd6068332cc79` (default branch `master`) |
| Licence | BSD-3-Clause (repository `LICENSE`) |
| Fetched | 2026-11-30, GitHub tarball of the commit above |
| What it is | Four independent batch programs: `TOPACCTS` (reads the 80-byte customer file `CUSTRECS`, writes `TOPFILE`, a report of customers with a balance over 8,500,000.00, with a dated heading), `FIZZBUZZ`, and two hello-world style programs (`HELLOCBL` reads a sequential file `SOMECBL`, `HELLOTSO` ACCEPTs from stdin). `TOPACCTS` reads its input twice and, as published, re-tests the last record after AT END (legacy behaviour the migration must keep). Three JCL jobs compile and run them on z/OS. No CALLs, no copybooks. This is a small "one-off programs" repository, kept as a cheap baseline bench. |

## Files

The repository's `source/` directory, complete and unchanged: `fizzbuzz.cob hellocbl.cob hellotso.cob
topaccts.cob hellocbl.jcl hellotso.jcl topaccts.jcl ping.rexx`. The four `.cob` files are byte-identical to the
X-COBOL copies. sha256 of each file is recorded in `bench/repos/README.md`.

## Changes

None. (`ping.rexx` is a REXX script, not COBOL; the harness ignores it.)
