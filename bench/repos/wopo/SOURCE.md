# wopo

- Origin: https://github.com/heddwch/WOPO (X-COBOL: heddwch_WOPO)
- Commit: 22de00773352049da589fcb6cd0e4c5607728443 (2018-09-14), fetched 2026-11-30
- License: BSD-2-Clause (LICENSE copied unchanged)
- Taken: the 10 `*.COB` programs. Not taken: `channel.c` (C helper), `gnu-cobol.sh`, README.
- Changes: none (byte for byte).
- What it is: an IRC bot in GnuCOBOL (message parsing, string encode/decode, a Brainfuck interpreter, config
  files). Mostly pure string/CALL logic.
- Expected lanes (dry plan): 7 verified, 3 tests (`WOPO`, `WOPO-CNF`, `PRINT-CONFIG` use INDEXED/RELATIVE files).
