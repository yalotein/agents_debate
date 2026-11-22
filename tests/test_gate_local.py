"""The local gate replaces CI (owner ruling F12): it must keep every step CI ran."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "gate_local.sh"
HOOK = ROOT / "scripts" / "hooks" / "pre-push"

# One fragment per step of .github/workflows/ci.yml.
CI_STEPS = (
    "-m pytest -q -p no:cacheprovider tests",
    # examples/ is user-facing code too (NEW-080).
    "-m ruff check agents_debate/ tests/ examples/",
    "-m black --check agents_debate/ tests/ examples/",
    "-m mypy agents_debate/",
    "scan_secrets.py --self-test",
    'secrets-tracked) run "$step" "$PY" scripts/scan_secrets.py ;;',
    "scan_secrets.py --history",
    "-m pip_audit --skip-editable",
    "scripts/scan_container.sh",
    "-m build",
    "scan_secrets.py --artifacts",
    "verify_artifact_boundary.py",
    "http.create_app().openapi()",  # the server extra delivered fastapi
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


def _tier2_setup(env: dict) -> str:
    # Both cases stop before the gate makes a scratch dir or starts anything.
    script = "repo_root=$PWD logdir=/nonexistent PY=python; . scripts/gate_tier2.sh; "
    script += 'tier2_setup; echo "$?|$t2_key"'
    result = subprocess.run(
        ["bash", "-c", script], cwd=ROOT, env={**os.environ, **env}, capture_output=True, text=True
    )
    return result.stdout.strip()


def test_tier2_without_an_am_checkout_or_a_runtime_names_the_missing_key(tmp_path):
    assert _tier2_setup({"AD_GATE_AM_ROOT": str(tmp_path)}) == "1|AD_GATE_AM_ROOT"

    (tmp_path / "agents_memory" / "platform").mkdir(parents=True)
    (tmp_path / "agents_memory" / "platform" / "app.py").write_text("", encoding="utf-8")
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    env = {"AD_GATE_AM_ROOT": str(tmp_path), "C": str(tmp_path / "no-runtime")}
    assert _tier2_setup(env) == "1|AGENTS_MEMORY_TEST_QA_DSN"


def test_gate_refuses_an_unknown_tier():
    result = subprocess.run(["bash", str(GATE), "--tier", "3"], capture_output=True, text=True)
    assert result.returncode == 2 and "--tier 1|2" in result.stderr


WEB_PARTS = (
    "install --frozen-lockfile",
    "pnpm -C web typecheck",
    "pnpm -C web lint",
    "pnpm -C web test",
    "pnpm -C web test:locales",  # the en/zh catalogue key-equality test
    "pnpm -C web build",
    "pnpm -C web check:api",
)


def _web_check(path: str) -> subprocess.CompletedProcess:
    script = f"eval \"$(sed -n '/^web_check() {{/,/^}}/p' {GATE})\"; PATH={path} web_check"
    return subprocess.run(["/bin/bash", "-c", script], cwd=ROOT, capture_output=True, text=True)


def test_tier1_runs_the_web_app_checks():
    text = GATE.read_text(encoding="utf-8")
    assert 'STEPS="tests ruff black mypy web ' in text
    assert [part for part in WEB_PARTS if part not in text] == []


def test_web_step_fails_without_node_or_pnpm(tmp_path):
    no_node = _web_check(str(tmp_path))
    assert no_node.returncode == 1 and "web: node is not on PATH" in no_node.stdout
    (tmp_path / "node").symlink_to("/usr/bin/true")
    no_pnpm = _web_check(str(tmp_path))
    assert no_pnpm.returncode == 1 and "web: pnpm is not on PATH" in no_pnpm.stdout


def test_the_contract_gate_runs_only_the_contract_file_and_a_skip_fails(tmp_path):  # row 8.4
    script = ROOT / "scripts" / "gate_contract.sh"
    assert "tier2_tests tests/contract/test_memory_front_door.py" in script.read_text("utf-8")
    env = {**os.environ, "AD_GATE_AM_ROOT": str(tmp_path), "TMPDIR": str(tmp_path)}
    result = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True)
    assert result.returncode == 1 and "SKIPPED: AD_GATE_AM_ROOT" in result.stdout
