"""config.yaml source.dialect -> verifier config (Phase 0 TEAM_NOTES 2): one rule for the adapter and Phase 0."""

from __future__ import annotations

import pytest

from verifier.config import UnsupportedDialect, VerifierConfig, config_for_dialect


@pytest.mark.parametrize("d", [None, "", "default", "DEFAULT", " default "])
def test_default_dialect_gives_the_default_oracle(d: str | None) -> None:
    cfg = config_for_dialect(d)
    assert cfg.cobol.std == "default"
    assert cfg.model_dump() == VerifierConfig().model_dump()  # identical to calling verify() without config


@pytest.mark.parametrize("d", ["ibm", "mf", "cobol85", "nonsense"])
def test_unvalidated_dialects_are_refused_not_silently_ignored(d: str) -> None:
    with pytest.raises(UnsupportedDialect, match="validated for default only"):
        config_for_dialect(d)
