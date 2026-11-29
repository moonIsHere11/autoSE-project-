"""Access to GnuCOBOL through the verifier's sandbox, configured exactly like Phase 2 (ADR-0001)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from verifier.config import VerifierConfig, config_for_dialect
from verifier.sandbox.docker_runner import DockerRunner
from verifier.sandbox.limits import SandboxLimits


@dataclass
class Toolbox:
    config: VerifierConfig
    runner: DockerRunner
    cache_dir: Path
    _versions: dict[str, str] = field(default_factory=dict)

    def versions(self) -> dict[str, str]:
        """Tool versions recorded in the manifest; stable across runs (no image digest timestamps)."""
        if not self._versions:
            self._versions = self.read_versions()
        return self._versions

    def read_versions(self) -> dict[str, str]:
        res = self.runner.run(["cat", "/opt/toolchain/versions.json"], mounts=[], timeout_s=60)
        out: dict[str, str] = {"image": self.config.image}
        if res.ok:
            data = json.loads(res.stdout.decode("utf-8", errors="replace"), strict=False)
            for k, v in data.items():
                out[str(k)] = str(v)
        cobc = self.runner.run(["cobc", "--version"], mounts=[], timeout_s=60)
        out["cobc"] = cobc.stdout.decode("utf-8", errors="replace").splitlines()[0].strip()
        return out


def make_toolbox(cache_dir: Path, dialect: str | None = None) -> Toolbox:
    # Phase 0 must see the program exactly as Phase 2's oracle does (principle 2): both turn
    # config.yaml source.dialect into the verifier config with the same function (TEAM_NOTES 2).
    cfg = VerifierConfig()
    if dialect is not None:
        cfg = config_for_dialect(dialect)
    runner = DockerRunner(cfg.image, SandboxLimits.from_config(cfg.limits))
    runner.check_available()
    return Toolbox(cfg, runner, cache_dir)
