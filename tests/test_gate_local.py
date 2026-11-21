"""The local gate replaces CI (owner ruling F12): it must keep every step CI ran."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "gate_local.sh"
HOOK = ROOT / "scripts" / "hooks" / "pre-push"

# One fragment per step of .github/workflows/ci.yml.
CI_STEPS = (
    "-m pytest -q -p no:cacheprovider tests",
    # examples/ is user-facing code too (NEW-080).
    "-m ruff check agents_debate/ gui/ tests/ examples/",
    "-m black --check agents_debate/ gui/ tests/ examples/",
    "-m mypy agents_debate/",
    "scan_secrets.py --self-test",
    'secrets-tracked) run "$step" "$PY" scripts/scan_secrets.py ;;',
    "scan_secrets.py --history",
    "-m pip_audit --skip-editable",
    "scripts/scan_container.sh",
    "-m build",
    "scan_secrets.py --artifacts",
    "verify_artifact_boundary.py",
    "FASTAPI_AVAILABLE",
)


def test_gate_runs_every_ci_step_and_parses():
    text = GATE.read_text(encoding="utf-8")
    assert [step for step in CI_STEPS if step not in text] == []
    subprocess.run(["bash", "-n", str(GATE)], check=True)


def test_pre_push_hook_runs_the_gate():
    assert os.access(HOOK, os.X_OK) and os.access(GATE, os.X_OK)
    assert "scripts/gate_local.sh" in HOOK.read_text(encoding="utf-8")
    assert "git config core.hooksPath scripts/hooks" in (ROOT / "CONTRIBUTING.md").read_text(
        encoding="utf-8"
    )
