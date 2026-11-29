"""T0: binary floating point inside expressions (not only fields) is detected (RESULTS.md: 8 of 12 surviving
planted bugs were "decimal arithmetic done in double")."""

from __future__ import annotations

from pathlib import Path

from verifier.langpacks.java.pack import JavaPack

SRC = """package corpus;
import java.math.BigDecimal;
public class Calc {
    long wsA;
    long wsB;
    BigDecimal wsC = BigDecimal.ONE;
    void cast() { wsA = (long) ((double) (wsA) * (wsB)); }
    void bigdec() { wsC = new BigDecimal(wsC.doubleValue() * wsC.doubleValue()); }
    void literal() { wsA = (long) (wsB * 1.5); }
    void local() { double t = wsA; wsA = (long) t; }
    void clean() { wsA = (wsA * wsB) % 1000; }
}
"""


def test_java_index_records_every_floating_point_form(tmp_path: Path) -> None:
    (tmp_path / "Calc.java").write_text(SRC, "utf-8")
    idx = JavaPack().index(tmp_path)
    kinds = {k for k, _f, _l in idx.float_uses}
    lines = {line for _k, _f, line in idx.float_uses}
    assert "double" in kinds  # the cast and the local
    assert "doubleValue()" in kinds  # BigDecimal -> double
    assert "1.5" in kinds  # float literal
    assert {7, 8, 9, 10} <= lines and 11 not in lines  # clean() has none
