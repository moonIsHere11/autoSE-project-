# aoc2021-galoisgirl: provenance

| | |
|---|---|
| Dataset | **X-COBOL** (Ali, Manjunath, Chimalakonda; arXiv 2306.04892), Zenodo doi [10.5281/zenodo.7968845](https://doi.org/10.5281/zenodo.7968845), v1 2023-05-23, CC BY 4.0. The repository is one of its 84 licensed repositories (folder `COBOL_Files/GaloisGirl_Coding/`; metadata licence "MIT License"). |
| Original repository | https://github.com/GaloisGirl/Coding (Anna Kosieradzka's Advent of Code solutions, written for GnuCOBOL) |
| Commit | `24870ff58c3e5c155547276f7a6fd3e613f60b5e` (default branch `master`, last push 2021-12-25) |
| Licence | MIT (repository `LICENSE`; same in the X-COBOL metadata) |
| Fetched | 2026-11-30, GitHub tarball of the commit above |
| What it is | Advent of Code 2021, days 1-4, parts a and b. Each part is a batch program that reads the day's puzzle input from a LINE SEQUENTIAL file (`dNN.input`, both parts of a day read the same file and record layout), computes, and DISPLAYs the answer. Day 3 uses bit/digit counting over tables, day 4 is bingo over OCCURS 3-D tables with UNSTRING/NUMVAL. |

## Files

`AdventOfCode2021/d01a.cob d01b.cob d02a.cob d02b.cob d03a.cob d03b.cob d04a.cob d04b.cob`, byte-identical to the
commit above:

| File | sha256 |
|---|---|
| d01a.cob | `6bec3638057def3ad6bd3bcdaaa792d7a50615b23fb7cf3dfddfed7c64086ba5` |
| d01b.cob | `f93389c624ceea1019f31557de3a1eddb26d9cb576ec44a313f3233339945f85` |
| d02a.cob | `d0dba6650e00f56937bc883bfc3d485b868c4cb5d00ca3cfa4c41352371363b7` |
| d02b.cob | `b35663d4c905174133b07ffd4fb60283e3f1fb07585d4f6ec411533636fa1ef2` |
| d03a.cob | `b1dbbb2a7d005380d860fa94c3c086f7960690dc2b5b9fa6aab21ac3351fb915` |
| d03b.cob | `41d00b8b66b660bad619db9718fcf35d7c768f5e781c479a90a91c3cf74af1ad` |
| d04a.cob | `105ddcc960359820b195e2e7dfa947304c9d8d19fc389375dd8411f12f57db7e` |
| d04b.cob | `4837f99f7966c24695375aaf92a88ed18e50952dd41b123ad0bab809f28faad9` |

## Changes

1. **Subset.** The repository holds 72 COBOL programs (AoC 2020 and 2021, plus four small exercises). We took
   the first four days of 2021 (8 programs, 679 lines) to fit the study's budget (3-8 programs, under ~2k lines).
   The first four days are a natural cut (they are the smallest and need no SORT; days 7, 9 and 10 use SORT and
   would be skipped anyway). No program was edited and nothing was added.
2. **Taken from GitHub rather than from the Zenodo zip.** X-COBOL flattened each repository into one folder, so
   `AdventOfCode2020/dNN*.cob` and `AdventOfCode2021/dNN*.cob` collided: in the zip, `d01a`-`d02b` are the 2021
   files (byte-identical to the staged ones) but `d03a`-`d04b` are the 2020 solutions. Staging from the pinned
   commit keeps one coherent year.
3. **No puzzle inputs.** Advent of Code inputs are not redistributable and the repository does not include them;
   the verifier generates input files. For a sanity check we ran days 1-2 on the public examples from the puzzle
   text and got the published answers (7, 5, 150, 900).
