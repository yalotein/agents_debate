"""Secrets the agents_memory way (plan row 4.6, design 50 sections 3.1-3.7).

config/secrets.env.example is the template, scripts/gen_secrets.sh fills the generated
keys, scripts/secrets.sh is sourced to export the file and build the three DSNs. Every
value here is generated per test run; no real secret is read.
"""

import os
import re
import stat
import subprocess
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from tests.tier2 import throwaway

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "config" / "secrets.env.example"
GENERATED = ("AD_APP_PASSWORD", "AD_RUNNER_PASSWORD", "AD_MIGRATE_PASSWORD", "AD_SECRET_KEY")
DSNS = (
    ("AD_DSN", "ad_app", "AD_APP_PASSWORD"),
    ("AD_RUNNER_DSN", "ad_runner", "AD_RUNNER_PASSWORD"),
)
DSNS += (("AD_MIGRATE_DSN", "ad_migrate", "AD_MIGRATE_PASSWORD"),)


def _env(target: Path, **extra: str) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("AD_")}
    return {**env, "SECRETS_ENV": str(target), **extra}


def _gen(target: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["sh", "scripts/gen_secrets.sh"],
        cwd=ROOT,
        env=_env(target),
        capture_output=True,
        text=True,
        check=True,
    )


def _values(target: Path) -> dict:
    lines = target.read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if re.match(r"^[A-Z][A-Z0-9_]*=", line))


def _source(target: Path, shell: str = "bash", **extra: str) -> subprocess.CompletedProcess:
    script = ". scripts/secrets.sh; echo rc=$?; for n in AD_DSN AD_RUNNER_DSN AD_MIGRATE_DSN; do eval echo $n=\\${$n:-}; done"
    return subprocess.run(
        [shell, "-c", script], cwd=ROOT, env=_env(target, **extra), capture_output=True, text=True
    )


def test_generator_fills_every_generated_key_writes_mode_600_and_prints_names_only(tmp_path):
    target = tmp_path / "secrets.env"
    result = _gen(target)

    values = _values(target)
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    for name in GENERATED[:3]:
        assert re.fullmatch(r"[0-9a-f]{64}", values[name]), name
    Fernet(values["AD_SECRET_KEY"].encode())
    assert all(f"+ {name}" in result.stdout for name in GENERATED)
    assert not any(values[name] in result.stdout + result.stderr for name in GENERATED)


def test_generator_rerun_changes_no_line_keeps_a_set_value_and_appends_a_missing_key(tmp_path):
    target = tmp_path / "secrets.env"
    _gen(target)
    first = target.read_text(encoding="utf-8")
    _gen(target)
    assert target.read_text(encoding="utf-8") == first
    backup = tmp_path / "secrets.env.bak"
    assert stat.S_IMODE(backup.stat().st_mode) == 0o600

    old = _values(target)
    kept = "\n".join(line for line in first.splitlines() if not line.startswith("AD_SECRET_KEY="))
    target.write_text(kept.replace(old["AD_APP_PASSWORD"], "set-by-hand-7Q2"), encoding="utf-8")
    _gen(target)
    new = _values(target)
    assert new["AD_APP_PASSWORD"] == "set-by-hand-7Q2"
    assert new["AD_RUNNER_PASSWORD"] == old["AD_RUNNER_PASSWORD"]
    Fernet(new["AD_SECRET_KEY"].encode())


@pytest.mark.parametrize("shell", ["bash", "sh"])
def test_loader_builds_the_three_dsns_and_a_dsn_already_set_wins(tmp_path, shell):
    target = tmp_path / "secrets.env"
    _gen(target)
    values = _values(target)
    preset = "postgresql://ad_runner:preset@127.0.0.1:5432/other_qa"
    result = _source(target, shell, AD_RUNNER_DSN=preset)

    assert "rc=0" in result.stdout, result.stderr
    address = "127.0.0.1:5432/agents_memory"
    for name, role, password in DSNS[0], DSNS[2]:
        built = "postgresql://" + role + ":" + values[password] + "@" + address
        assert f"{name}={built}\n" in result.stdout, name
    assert f"AD_RUNNER_DSN={preset}" in result.stdout

    with target.open("a", encoding="utf-8") as handle:
        handle.write("AD_PG_ADDR=127.0.0.1:55492/agents_memory_qa\n")
    lines = _source(target, shell).stdout.splitlines()
    for name, role, _ in DSNS:
        dsn = next(line.split("=", 1)[1] for line in lines if line.startswith(f"{name}="))
        assert throwaway(dsn) and dsn.startswith(f"postgresql://{role}:"), name


@pytest.mark.parametrize("mode", [0o640, 0o604, 0o620])
def test_loader_refuses_a_file_group_or_others_may_open_and_keeps_the_shell(tmp_path, mode):
    target = tmp_path / "secrets.env"
    _gen(target)
    target.chmod(mode)
    result = _source(target)

    assert "rc=1" in result.stdout  # the shell went on after the refused source
    assert "AD_DSN=\n" in result.stdout
    assert "chmod 600" in result.stderr


def test_loader_warns_by_name_about_placeholders_and_builds_no_dsn_from_one(tmp_path):
    target = tmp_path / "secrets.env"
    target.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    target.chmod(0o600)
    result = _source(target)

    assert "rc=0" in result.stdout
    assert all(name in result.stderr for name in GENERATED)
    assert "AD_DSN=\n" in result.stdout and "CHANGEME" not in result.stdout + result.stderr


def test_example_tags_every_name_holds_placeholders_only_and_no_removed_name():
    text = EXAMPLE.read_text(encoding="utf-8")
    lines = text.splitlines()
    names = [
        (i, m.group(1))
        for i, line in enumerate(lines)
        if (m := re.match(r"^#? ?([A-Z][A-Z0-9_]*)=", line))
    ]
    assert len(names) > 20
    generated = set()
    for index, name in names:
        block = []
        for line in reversed(lines[:index]):
            if not line.startswith("#") or line.startswith("###"):
                break
            block.append(line)
        tags = " ".join(block)
        assert re.search(r"\[(GENERATED|YOU PROVIDE|DEFAULT OK|OPTIONAL)", tags), name
        assert "[SECRET]" in tags or "[NOT SECRET]" in tags, name
        if "[GENERATED]" in tags:
            generated.add(name)
    assert generated == set(GENERATED)
    values = {
        name: value
        for name, value in (
            line.split("=", 1) for line in lines if "=" in line and line[0].isupper()
        )
    }
    assert all("CHANGEME" in values[name] for name in GENERATED)
    assert all(values[name] == "" for name in values if name not in GENERATED)

    removed = r"MODERATOR_LLM|OPENROUTER_|OPENAI_|ANTHROPIC_API_KEY|MINIMAX_|AI_PROVIDER|AI_MODEL"
    removed += r"|DEBATE_CONTROL_TOKEN|AGENTS_MEMORY_DSN|TRUSTED_USER_HEADER|USER_ID_SECRET"
    assert not re.search(removed, text)
    assert not re.search(r"^#? ?AM_PG_OWNER_DSN=", text, re.MULTILINE)


def test_git_ignores_the_secrets_file_its_backup_and_variants_but_not_the_example():
    paths = ["secrets.env", "secrets.env.bak", "secrets.local.env", "config/secrets.env.example"]
    result = subprocess.run(
        ["git", "check-ignore", *paths], cwd=ROOT, capture_output=True, text=True
    )
    assert result.stdout.split() == paths[:3]


def test_throwaway_guard_accepts_only_loopback_qa_or_test_databases():
    assert throwaway("postgresql://u:p@127.0.0.1:55492/agents_memory_qa")
    assert throwaway("postgresql://u:p@localhost/ad_test")
    assert not throwaway("postgresql://u:p@127.0.0.1:5432/agents_memory")
    assert not throwaway("postgresql://u:p@db.internal.invalid:5432/agents_memory_qa")
