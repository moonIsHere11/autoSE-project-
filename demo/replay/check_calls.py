"""Differential test of FEEASSES / STMTGEN (+ FEECALC) : GnuCOBOL vs the replay Java.

usage: python3 demo/replay/check_calls.py [JAVA_SRC_DIR]   (work dir: $CALLTEST_DIR, default /tmp/lvmc-calltest)
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EST = REPO / "demo/estate"
JSRC = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "demo/replay/java"
W = Path(os.environ.get("CALLTEST_DIR", "/tmp/lvmc-calltest"))
IMAGE = "cobol-verifier-toolchain:0.1.0"


def zoned(cents: int, n: int, signed: bool, negzero: bool = False) -> str:
    s = str(abs(cents)).zfill(n)[-n:]
    if signed and (cents < 0 or negzero):
        s = s[:-1] + chr(ord("p") + int(s[-1]))
    return s


def mem(mid, tier, bal, ytd=0, status="A", name="MEMBER", negzero=False):
    return f"{mid:<6.6}{tier:1.1}{zoned(bal, 9, True, negzero)}{zoned(ytd, 7, False)}{status:1.1}{name:<16.16}"


CASES = {
    "empty": [],
    "basic_mix": [
        mem("A00001", "G", 250000, 1200, "A", "ALVAREZ"),
        mem("A00002", "S", 99999, 0, "A", "BRIGHT"),
        mem("A00003", "S", 100000, 0, "A", "CHEN"),
        mem("A00004", "B", 45000, 900, "A", "DUBOIS"),
        mem("A00005", "B", -20000, 450, "A", "EKWUEME"),
        mem("A00006", "X", 1000, 0, "A", "FARRAGUT"),
        mem("A00007", "G", 5000, 0, "C", "GRANT"),
    ],
    "rounding": [
        mem("R00001", "G", 2500),      # 25.00 x 0.0042 = 0.105  -> 0.11
        mem("R00002", "B", -200),      # fee 4.505 -> 4.51; interest -0.035 -> -0.04
        mem("R00003", "B", -600),      # interest -0.105 -> -0.11
        mem("R00004", "S", 1613),      # 16.13 x 0.0031 = 0.050003 -> 0.05
        mem("R00005", "S", 1129),      # 11.29 x 0.0031 = 0.034999 -> 0.03
        mem("R00006", "Q", 50),        # 0.50 x 0.001 = 0.0005 -> 0.00
        mem("R00007", "Q", 500),       # 5.00 x 0.001 = 0.005 -> 0.01
        mem("R00008", "B", -1220000),  # fee exactly 35.00
        mem("R00009", "B", -1220004),  # 35.0001 -> 35.00
        mem("R00010", "B", -1220200),  # 35.005 -> 35.01 -> cap 35.00
        mem("R00011", "G", -1),        # -0.01
        mem("R00012", "S", 1),
    ],
    "boundaries": [
        mem("B00001", "G", 999999999, 9999999),   # max balance, YTD max
        mem("B00002", "B", -999999999, 9999999),  # min balance: interest overflow, fee cap
        mem("B00003", "B", -571428542),           # -99999.99485 -> fits
        mem("B00004", "B", -571428543),           # overflow
        mem("B00005", "S", -571428571),
        mem("B00006", "G", 0, 0, "A", "ZERO", True),  # negative zero balance
        mem("B00007", "S", 0),
        mem("B00008", "B", 0, 9999550),           # YTD wraps with 4.50 fee
        mem("B00009", "G", 999990000),            # limit hit after interest
    ],
    "bad_records": [
        mem("C00001", "G", 10000),
        "C00002Gxxxxxxxxx0000000AJUNK",
        "C00003S12345678",
        mem("C00004", "S", -50000, 0, "A", "FOLLOWS BAD"),
        "",
        "XYZ",
    ],
    "closed_and_unknown": [
        mem("D00001", " ", 10000),
        mem("D00002", "g", 10000),
        mem("D00003", "B", -10000, 0, "C"),
        mem("D00004", "S", 9999, 0, " "),
        mem("D00005", "G", 123456789, 0, "A", "LONGNAME-OVERFLOWING"),
    ],
}


import random

_rng = random.Random(7)
for _k in range(4):
    recs = []
    for i in range(250):
        mag = 10 ** _rng.randint(0, 9)
        bal = _rng.randint(0, mag - 1) * (-1 if _rng.random() < 0.4 else 1)
        recs.append(mem(f"X{_k}{i:04d}", _rng.choice("GSBGSBX "), bal, _rng.randint(0, 9999999),
                        _rng.choice("AAAAC"), f"RANDOM {i}", negzero=(bal == 0 and _rng.random() < 0.3)))
    CASES[f"random{_k}"] = recs


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def main() -> int:
    if W.exists():
        shutil.rmtree(W)
    (W / "cobol").mkdir(parents=True)
    (W / "jc").mkdir()
    for p in ["FEEASSES.cbl", "STMTGEN.cbl", "FEECALC.cbl", "MEMBREC.cpy"]:
        shutil.copy(EST / p, W / "cobol" / p)
    sh(["javac", "-nowarn", "-d", str(W / "jc")] + [str(JSRC / f) for f in ["Feecalc.java", "Feeasses.java", "Stmtgen.java"]])
    # case dirs
    for prog in ["FEEASSES", "STMTGEN"]:
        for name, recs in CASES.items():
            for side in ["cob", "java"]:
                d = W / "runs" / prog / name / side
                d.mkdir(parents=True)
                data = "".join(r + "\n" for r in recs)
                if name == "bad_records":
                    data = data[:-1]  # last line without newline
                (d / "MEMBIN").write_bytes(data.encode("latin-1"))
    script = (
        "set -e; cd /w/cobol; "
        "cobc -x -std=default FEEASSES.cbl FEECALC.cbl -o /w/FEEASSES; "
        "cobc -x -std=default STMTGEN.cbl FEECALC.cbl -o /w/STMTGEN; "
        "for prog in FEEASSES STMTGEN; do for d in /w/runs/$prog/*/cob; do "
        "(cd $d && set +e; /w/$prog > stdout 2> stderr; echo $? > rc); done; done"
    )
    sh(["docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-v", f"{W}:/w", IMAGE, "bash", "-c", script])
    fails = 0
    for prog, cls in [("FEEASSES", "Feeasses"), ("STMTGEN", "Stmtgen")]:
        for name in CASES:
            d = W / "runs" / prog / name / "java"
            r = subprocess.run(["java", "-cp", str(W / "jc"), f"app.{cls}"], cwd=d, capture_output=True)
            (d / "stdout").write_bytes(r.stdout)
            (d / "stderr").write_bytes(r.stderr)
            (d / "rc").write_text(f"{r.returncode}\n")
            c = W / "runs" / prog / name / "cob"
            files = sorted(set(os.listdir(c)) | set(os.listdir(d)) - {"stderr"})
            bad = []
            for f in files:
                if f == "stderr":
                    continue
                a = (c / f).read_bytes() if (c / f).exists() else None
                b = (d / f).read_bytes() if (d / f).exists() else None
                if a != b:
                    bad.append(f)
            status = "OK  " if not bad else "DIFF"
            fails += bool(bad)
            print(f"{status} {prog:9} {name:20} {' '.join(bad)}")
            for f in bad:
                print(f"   --- cobol {f}:\n{(c / f).read_text('latin-1') if (c / f).exists() else None}"
                      f"   --- java {f}:\n{(d / f).read_text('latin-1') if (d / f).exists() else None}")
    print("FAILURES:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
