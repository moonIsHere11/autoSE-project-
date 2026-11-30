"""Inter-program CALL: static call graph, IR lowering, interpreter semantics (GnuCOBOL 3.2, measured).

The expected outputs of `MAINP` + `SUBP` + `SUBQ` / `SUBS` were measured with the pinned GnuCOBOL
(`cobc -x -std=default -fformat=fixed MAINP.cbl SUBP.cbl SUBQ.cbl`); the docker test at the end
re-measures them so the hard-coded facts cannot go stale.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from verifier.cobol import interp, ir
from verifier.cobol.calls import CallGraph
from verifier.cobol.lexer import map_lines, tokenize
from verifier.cobol.parser import parse_source
from verifier.cobol.syntax import Program
from verifier.sandbox.docker_runner import DockerRunner, Mount

MAINP = """
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MAINP.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-A PIC S9(5) VALUE 10.
       01 WS-B PIC X(3) VALUE "ABC".
       01 WS-REC.
          05 WS-X PIC 9(3) VALUE 1.
          05 WS-Y PIC 9(3) VALUE 2.
       PROCEDURE DIVISION.
       MAIN-PARA.
           MOVE 7 TO RETURN-CODE
           CALL 'SUBP' USING WS-A WS-B
           DISPLAY "RC1=" RETURN-CODE " A=" WS-A " B=" WS-B
           MOVE 7 TO RETURN-CODE
           CALL 'SUBP' USING BY CONTENT WS-A BY REFERENCE WS-B
           END-CALL
           DISPLAY "RC2=" RETURN-CODE " A=" WS-A " B=" WS-B
           CALL 'SUBP' USING WS-Y WS-B
           DISPLAY "RC3=" RETURN-CODE " REC=" WS-REC
           CALL 'SUBQ'
           DISPLAY "RC4=" RETURN-CODE
           EXIT PROGRAM
           DISPLAY "AFTER EXIT PROGRAM"
           GOBACK.
"""

SUBP = """
       IDENTIFICATION DIVISION.
       PROGRAM-ID. SUBP.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-COUNT PIC 9(3) VALUE 0.
       LINKAGE SECTION.
       01 L-A PIC S9(3).
       01 L-B PIC X(3).
       PROCEDURE DIVISION USING L-A L-B.
       SUB-MAIN.
           ADD 1 TO WS-COUNT
           DISPLAY "IN SUBP COUNT=" WS-COUNT " RC=" RETURN-CODE
                   " LA=" L-A " LB=" L-B
           ADD 5 TO L-A
           MOVE "XYZ" TO L-B
           IF WS-COUNT = 1
              MOVE 3 TO RETURN-CODE
           END-IF.
"""

SUBQ = """
       IDENTIFICATION DIVISION.
       PROGRAM-ID. SUBQ.
       PROCEDURE DIVISION.
       Q-MAIN.
           DISPLAY "IN SUBQ RC=" RETURN-CODE
           MOVE 42 TO RETURN-CODE
           EXIT PROGRAM.
"""

SUBS = SUBQ.replace("PROGRAM-ID. SUBQ.", "PROGRAM-ID. SUBS.").replace("MOVE 42", "MOVE 9").replace(
    "EXIT PROGRAM.", "STOP RUN.")
MAINS = MAINP.replace("PROGRAM-ID. MAINP.", "PROGRAM-ID. MAINS.").replace("CALL 'SUBQ'", "CALL 'SUBS'")

# measured: RETURN-CODE is per program (the callee starts at 0 and keeps its own value across CALLs,
# whatever the caller set); the caller's RETURN-CODE becomes the callee's; BY CONTENT changes are
# not seen by the caller; a LINKAGE item shorter than the argument sees its first bytes; EXIT PROGRAM
# in the main program does nothing; GOBACK in the main program ends the run with its RETURN-CODE.
MAINP_STDOUT = (
    b"IN SUBP COUNT=001 RC=+000000000 LA=+000 LB=ABC\n"
    b"RC1=+000000003 A=+00510 B=XYZ\n"
    b"IN SUBP COUNT=002 RC=+000000003 LA=+005 LB=XYZ\n"
    b"RC2=+000000003 A=+00510 B=XYZ\n"
    b"IN SUBP COUNT=003 RC=+000000003 LA=+002 LB=XYZ\n"
    b"RC3=+000000003 REC=001007\n"
    b"IN SUBQ RC=+000000000\n"
    b"RC4=+000000042\n"
    b"AFTER EXIT PROGRAM\n"
)
MAINP_RC = 42
# measured: STOP RUN in a callee ends the run with the callee's RETURN-CODE
MAINS_STDOUT = MAINP_STDOUT.split(b"RC4=")[0]
MAINS_RC = 9


def _fixed(src: str) -> str:
    return "\n".join(src.strip("\n").splitlines())


def _parse(src: str, name: str) -> Program:
    lines = [ln[7:72] if len(ln) > 6 and ln[6] != "*" else "" for ln in _fixed(src).splitlines()]
    text = f'#line 1 "{name}"\n' + "\n".join(lines)
    return parse_source(tokenize(map_lines(text, name)), name)[0]


def _irs(*srcs: tuple[str, str]) -> dict[str, ir.IrProgram]:
    out = {}
    for src, name in srcs:
        p = _parse(src, name)
        out[p.program_id] = ir.lower_program(p)
    return out


def _calls(irp: ir.IrProgram) -> list[ir.Stmt]:
    return [s for s in irp.walk() if isinstance(s, ir.Call | ir.Unsupported)]


# ---------------------------------------------------------------------------------------------
# lowering
# ---------------------------------------------------------------------------------------------
def test_call_lowering_by_reference_and_content() -> None:
    irs = _irs((MAINP, "MAINP.cbl"))
    calls = [s for s in irs["MAINP"].walk() if isinstance(s, ir.Call)]
    assert [c.target for c in calls] == ["SUBP", "SUBP", "SUBP", "SUBQ"]
    assert [(a.ref.item.name, a.by) for a in calls[0].args] == [("WS-A", "reference"), ("WS-B", "reference")]
    assert [(a.ref.item.name, a.by) for a in calls[1].args] == [("WS-A", "content"), ("WS-B", "reference")]
    assert calls[3].args == []
    assert irs["MAINP"].interpretability() is None


def _one_call(stmt: str) -> ir.Stmt:
    src = f"""
       IDENTIFICATION DIVISION.
       PROGRAM-ID. C1.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-A PIC 9(3).
       01 WS-PGM PIC X(8) VALUE "SUBP".
       PROCEDURE DIVISION.
       P1.
           {stmt}
           STOP RUN.
"""
    return _calls(_irs((src, "C1.cbl"))["C1"])[0]


@pytest.mark.parametrize(("stmt", "construct"), [
    ("CALL WS-PGM USING WS-A", "CALL identifier WS-PGM (dynamic CALL)"),
    ("CALL 'SUBP' USING WS-A ON EXCEPTION DISPLAY 'X' END-CALL", "CALL ON EXCEPTION / ON OVERFLOW"),
    ("CALL 'SUBP' USING WS-A ON OVERFLOW DISPLAY 'X' END-CALL", "CALL ON EXCEPTION / ON OVERFLOW"),
    ("CALL 'SUBP' USING WS-A RETURNING WS-A", "CALL ... RETURNING"),
    ("CALL 'SUBP' USING BY VALUE WS-A", "CALL ... USING BY VALUE"),
    ("CALL 'SUBP' USING OMITTED", "CALL ... USING OMITTED"),
    ("CALL 'SUBP' USING BY CONTENT 'ABC'", "CALL ... USING a literal"),
    ("CALL 'SUBP' USING WS-A(1:2)", "CALL ... USING a reference-modified item"),
])
def test_unsupported_call_forms_are_named(stmt: str, construct: str) -> None:
    s = _one_call(stmt)
    assert isinstance(s, ir.Unsupported)
    assert s.construct == construct


def test_call_paragraph_is_t2_ineligible_with_the_call_reason() -> None:
    src = """
       IDENTIFICATION DIVISION.
       PROGRAM-ID. C2.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-A PIC 9(3) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM DO-CALL
           PERFORM BUMP
           STOP RUN.
       DO-CALL.
           CALL 'SUBX' USING WS-A.
       BUMP.
           ADD 1 TO WS-A.
"""
    irp = _irs((src, "C2.cbl"))["C2"]
    elig = ir.eligibility_report(irp)
    assert elig["DO-CALL"] == "CALL SUBX at C2.cbl:12: covered by T1 with linked callees"
    assert elig["MAIN-PARA"] is not None and elig["MAIN-PARA"].startswith("performs DO-CALL: CALL SUBX")
    assert elig["BUMP"] is None


def test_subprogram_is_interpretable_and_linkage_rules() -> None:
    irs = _irs((SUBP, "SUBP.cbl"))
    assert irs["SUBP"].interpretability() is None
    bad = SUBP.replace("PROCEDURE DIVISION USING L-A L-B.", "PROCEDURE DIVISION USING L-A.")
    assert _irs((bad, "SUBP.cbl"))["SUBP"].interpretability() == \
        "LINKAGE item L-B is not a PROCEDURE DIVISION USING parameter"
    byval = SUBP.replace("USING L-A L-B.", "USING BY VALUE L-A L-B.")
    assert _irs((byval, "SUBP.cbl"))["SUBP"].interpretability() == "PROCEDURE DIVISION USING BY VALUE"


# ---------------------------------------------------------------------------------------------
# interpreter
# ---------------------------------------------------------------------------------------------
def test_interpreter_call_semantics_match_gnucobol() -> None:
    irs = _irs((MAINP, "MAINP.cbl"), (SUBP, "SUBP.cbl"), (SUBQ, "SUBQ.cbl"))
    res = interp.run_program(irs["MAINP"], programs=irs)
    assert res.runtime_error is None
    assert res.stdout == MAINP_STDOUT
    assert res.return_code == MAINP_RC


def test_stop_run_in_callee_ends_the_run_with_its_return_code() -> None:
    irs = _irs((MAINS, "MAINS.cbl"), (SUBP, "SUBP.cbl"), (SUBS, "SUBS.cbl"))
    res = interp.run_program(irs["MAINS"], programs=irs)
    assert res.stdout == MAINS_STDOUT
    assert res.return_code == MAINS_RC


def test_storage_is_fresh_per_run() -> None:
    irs = _irs((MAINP, "MAINP.cbl"), (SUBP, "SUBP.cbl"), (SUBQ, "SUBQ.cbl"))
    first = interp.run_program(irs["MAINP"], programs=irs)
    second = interp.run_program(irs["MAINP"], programs=irs)
    assert first.stdout == second.stdout == MAINP_STDOUT


def test_callee_missing_from_the_model_is_refused() -> None:
    irs = _irs((MAINP, "MAINP.cbl"), (SUBP, "SUBP.cbl"))
    with pytest.raises(interp.InterpUnsupported, match="CALL SUBQ: the program is not available"):
        interp.run_program(irs["MAINP"], programs=irs)


def test_argument_shorter_than_linkage_item_is_refused() -> None:
    big = SUBP.replace("01 L-A PIC S9(3).", "01 L-A PIC S9(7).")
    irs = _irs((MAINP, "MAINP.cbl"), (big, "SUBP.cbl"), (SUBQ, "SUBQ.cbl"))
    with pytest.raises(interp.InterpUnsupported, match=r"argument WS-A \(5 bytes\) is shorter than LINKAGE item L-A"):
        interp.run_program(irs["MAINP"], programs=irs)


def test_too_few_arguments_and_recursion_are_refused() -> None:
    few = MAINP.replace("CALL 'SUBP' USING WS-A WS-B\n", "CALL 'SUBP' USING WS-A\n")
    irs = _irs((few, "MAINP.cbl"), (SUBP, "SUBP.cbl"), (SUBQ, "SUBQ.cbl"))
    with pytest.raises(interp.InterpUnsupported, match=r"passes 1 argument\(s\) for 2 USING"):
        interp.run_program(irs["MAINP"], programs=irs)
    rec = SUBQ.replace("MOVE 42 TO RETURN-CODE", "CALL 'MAINP'")
    irs = _irs((MAINP, "MAINP.cbl"), (SUBP, "SUBP.cbl"), (rec, "SUBQ.cbl"))
    with pytest.raises(interp.InterpUnsupported, match="recursive CALL"):
        interp.run_program(irs["MAINP"], programs=irs)


def test_subprogram_run_alone_has_no_linkage_storage() -> None:
    irs = _irs((SUBP, "SUBP.cbl"))
    with pytest.raises(interp.InterpUnsupported, match="LINKAGE item not bound by a CALL"):
        interp.run_program(irs["SUBP"])


def test_run_paragraph_of_a_subprogram_gives_linkage_its_own_storage() -> None:
    irs = _irs((SUBP, "SUBP.cbl"))
    res = interp.run_paragraph(irs["SUBP"], "SUB-MAIN", values={"L-A": "-7", "L-B": "QQQ"})
    assert res.fields["L-A"] == "-2" and res.fields["L-B"] == "XYZ"
    assert res.fields["RETURN-CODE"] == "3"


# ---------------------------------------------------------------------------------------------
# call graph
# ---------------------------------------------------------------------------------------------
def test_call_graph_closure_missing_dynamic_recursive() -> None:
    progs = [_parse(MAINP, "MAINP.cbl"), _parse(SUBP, "SUBP.cbl"), _parse(SUBQ, "SUBQ.cbl")]
    g = CallGraph(progs)
    cc = g.closure("MAINP")
    assert cc.callees == ["SUBP", "SUBQ"] and cc.problem() is None
    g2 = CallGraph(progs[:2])
    assert "program SUBQ is not defined in the COBOL directory" in (g2.closure("MAINP").problem() or "")
    dyn = _parse(MAINP.replace("CALL 'SUBQ'", "CALL WS-B"), "MAINP.cbl")
    assert (CallGraph([dyn, *progs[1:]]).closure("MAINP").problem() or "").startswith("dynamic CALL WS-B")
    rec = _parse(SUBQ.replace("MOVE 42 TO RETURN-CODE", "CALL 'MAINP'"), "SUBQ.cbl")
    assert "recursive CALL of MAINP" in (CallGraph([progs[0], progs[1], rec]).closure("MAINP").problem() or "")


def test_callee_literal_seeds_flow_to_caller_arguments() -> None:
    caller = _parse("""
       IDENTIFICATION DIVISION.
       PROGRAM-ID. CALLR.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-N PIC 9(3).
       01 WS-T PIC X.
       PROCEDURE DIVISION.
       P1.
           ACCEPT WS-T
           CALL 'CALLE' USING WS-N BY CONTENT WS-T
           STOP RUN.
""", "CALLR.cbl")
    callee = _parse("""
       IDENTIFICATION DIVISION.
       PROGRAM-ID. CALLE.
       DATA DIVISION.
       LINKAGE SECTION.
       01 L-N PIC 9(3).
       01 L-T PIC X.
       PROCEDURE DIVISION USING L-N L-T.
       P1.
           IF L-T = "Q"
               MOVE 1 TO L-N
           END-IF
           GOBACK.
""", "CALLE.cbl")
    seeds = CallGraph([caller, callee]).literal_seeds("CALLR")
    assert any(s.field == "WS-T" and s.value == "Q" for s in seeds)


# ---------------------------------------------------------------------------------------------
# subprogram drivers
# ---------------------------------------------------------------------------------------------
DRVSUB = """
       IDENTIFICATION DIVISION.
       PROGRAM-ID. DRVSUB.
       DATA DIVISION.
       LINKAGE SECTION.
       01 L-REC.
          05 L-AMT PIC S9(5)V99 COMP-3.
          05 L-CODE PIC X(2).
       01 L-CNT PIC S9(4) COMP.
       01 L-SEP PIC S9(3) SIGN IS LEADING SEPARATE.
       PROCEDURE DIVISION USING L-REC L-CNT L-SEP.
       P1.
           ADD 1 TO L-CNT
           MOVE "OK" TO L-CODE
           GOBACK.
"""


def test_driver_for_a_subprogram_runs_in_the_model() -> None:
    from verifier.cobol.driver import make_driver, preprocessed_text
    from verifier.langpacks.java.driver import java_source

    sub = _parse(DRVSUB, "DRVSUB.cbl")
    spec = make_driver(sub, {"DRVSUB"})
    assert not isinstance(spec, str), spec
    assert spec.records == [("L-REC", 6), ("L-CNT", 2), ("L-SEP", 4)]
    assert [(f.name, f.record, f.offset, f.size, f.usage, f.sign) for f in spec.fields] == [
        ("L-AMT", 0, 0, 4, "COMP-3", ""), ("L-CODE", 0, 4, 2, "DISPLAY", ""), ("L-CNT", 1, 0, 2, "COMP", ""),
        ("L-SEP", 2, 0, 4, "DISPLAY", "LEADING SEPARATE")]
    assert all(len(ln) <= 72 for ln in spec.text.splitlines())
    drv = parse_source(tokenize(map_lines(preprocessed_text(spec), spec.source_rel)), spec.source_rel)[0]
    irs = {"DRVSUB": ir.lower_program(sub), drv.program_id: ir.lower_program(drv)}
    res = interp.run_program(irs[drv.program_id], b"-12.5\nAB\n41\n-7\n", programs=irs)
    assert res.runtime_error is None
    assert res.stdout == b"L-AMT=-00012.50\nL-CODE=OK\nL-CNT=+0042\nL-SEP=-007\nRETURN-CODE=+000000000\n"
    java = java_source(spec, "acme.Drvsub")
    assert "int rc = acme.Drvsub.call(r0, r1, r2);" in java
    assert 'pic("S9(3)", "DISPLAY", "LEADING SEPARATE")' in java


@pytest.mark.parametrize("bad", ["05 L-CODE PIC X OCCURS 2.", "05 FILLER PIC X(2).", "05 L-CODE PIC ZZ9."])
def test_no_driver_for_linkage_shapes_it_cannot_reproduce(bad: str) -> None:
    from verifier.cobol.driver import make_driver

    src = DRVSUB.replace("05 L-CODE PIC X(2).", bad).replace('MOVE "OK" TO L-CODE', "CONTINUE")
    spec = make_driver(_parse(src, "DRVSUB.cbl"), set())
    assert isinstance(spec, str) and spec.startswith("no exact driver for LINKAGE item L-REC"), spec


# ---------------------------------------------------------------------------------------------
# the measured facts above, re-measured
# ---------------------------------------------------------------------------------------------
@pytest.mark.docker
def test_gnucobol_still_behaves_as_measured(runner: DockerRunner, tmp_path: Path) -> None:
    for name, src in (("MAINP", MAINP), ("SUBP", SUBP), ("SUBQ", SUBQ), ("SUBS", SUBS), ("MAINS", MAINS)):
        (tmp_path / f"{name}.cbl").write_text(_fixed(src) + "\n", "latin-1")
    script = ("set -e; cd /w; F='-x -std=default -fformat=fixed'\n"
              "cobc $F -o /tmp/p MAINP.cbl SUBP.cbl SUBQ.cbl; set +e; /tmp/p > out1; echo $? > rc1; set -e\n"
              "cobc $F -o /tmp/s MAINS.cbl SUBP.cbl SUBS.cbl; set +e; /tmp/s > out2; echo $? > rc2\n")
    res = runner.run(["bash", "-c", script], mounts=[Mount(tmp_path, "/w", False)], timeout_s=300)
    assert res.ok, res.text()
    assert (tmp_path / "out1").read_bytes() == MAINP_STDOUT
    assert int((tmp_path / "rc1").read_text()) == MAINP_RC
    assert (tmp_path / "out2").read_bytes() == MAINS_STDOUT
    assert int((tmp_path / "rc2").read_text()) == MAINS_RC


@pytest.mark.docker
def test_gnucobol_runs_the_generated_driver_like_the_model(runner: DockerRunner, tmp_path: Path) -> None:
    from verifier.cobol.driver import make_driver

    sub = _parse(DRVSUB, "DRVSUB.cbl")
    spec = make_driver(sub, set())
    assert not isinstance(spec, str)
    (tmp_path / "DRVSUB.cbl").write_text(_fixed(DRVSUB) + "\n", "latin-1")
    (tmp_path / "DRV.cbl").write_text(spec.text, "latin-1")
    (tmp_path / "in.txt").write_bytes(b"-12.5\nAB\n41\n-7\n")
    script = ("set -e; cd /w; cobc -x -std=default -fformat=fixed -o /tmp/d DRV.cbl DRVSUB.cbl\n"
              "set +e; /tmp/d < in.txt > out; echo $? > rc\n")
    res = runner.run(["bash", "-c", script], mounts=[Mount(tmp_path, "/w", False)], timeout_s=300)
    assert res.ok, res.text()
    assert (tmp_path / "out").read_bytes() == \
        b"L-AMT=-00012.50\nL-CODE=OK\nL-CNT=+0042\nL-SEP=-007\nRETURN-CODE=+000000000\n"
    assert int((tmp_path / "rc").read_text()) == 0


def test_t0_file_checks_attribute_each_class_to_its_own_program(tmp_path: Path) -> None:
    # A module puts several programs' classes in one target repo. With --units selecting only some of
    # them, the other classes' file opens must not be charged to the selected programs.
    from verifier.config import VerifierConfig
    from verifier.langpacks.base import PackContext
    from verifier.langpacks.java.pack import JavaPack
    from verifier.tiers.t0_static import StaticInput, run_t0b

    opener = """
       IDENTIFICATION DIVISION.
       PROGRAM-ID. OPENER.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT OUT-FILE ASSIGN TO "OUTF" ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD OUT-FILE.
       01 OUT-REC PIC X(10).
       PROCEDURE DIVISION.
       P1.
           OPEN OUTPUT OUT-FILE
           CLOSE OUT-FILE
           STOP RUN.
"""
    src = tmp_path / "src" / "app"
    src.mkdir(parents=True)
    (src / "Opener.java").write_text('package app;\npublic class Opener {\n  void p1() throws Exception {\n'
                                     '    new java.io.FileOutputStream("OUTF").close();\n  }\n}\n', "utf-8")
    (src / "Subp.java").write_text("package app;\npublic class Subp {\n  public static int call(byte[]... a) "
                                   "{ return 0; }\n  void subMain() {}\n}\n", "utf-8")
    pack = JavaPack()
    cfg = VerifierConfig()
    ctx = PackContext(cfg, DockerRunner(cfg.image), tmp_path, None, None)
    idx = pack.index(tmp_path)
    subp, opn = _parse(SUBP, "SUBP.cbl"), _parse(opener, "OPENER.cbl")
    rs, ro = pack.resolve_program(ctx, idx, subp, None), pack.resolve_program(ctx, idx, opn, None)
    alone = run_t0b(StaticInput("java", pack.static_rules(), idx, tmp_path, [(subp, rs)], set(), None, []))
    charged = [c for c in alone.by_program["SUBP"] if c.name == "forbidden_api"]
    assert charged and charged[0].status.value == "FAIL"  # Opener.java looks shared without the owners
    owned = run_t0b(StaticInput("java", pack.static_rules(), idx, tmp_path, [(subp, rs)], set(), None, [],
                                owners=[(subp, rs), (opn, ro)]))
    assert all(c.status.value != "FAIL" for c in owned.by_program["SUBP"] if c.name == "forbidden_api")
