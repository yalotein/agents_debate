"""Contract tests for the example systemd runner unit (rescue row 10.2, RC-23).

Validates the unit file parses with ``configparser``, aligns with the current runner CLI
and ruling F18 environment variables, and carries the required security and cgroup
hardening directives. Live ``systemd-analyze verify`` and ``systemctl start`` require a
Linux systemd host and are documented in ``docs/DEPLOYMENT.md``.
"""

import configparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UNIT_PATH = ROOT / "deploy" / "agents-debate.service.example"


def _parse_unit() -> tuple[configparser.ConfigParser, dict[str, list[tuple[str, str]]], str]:
    text = UNIT_PATH.read_text(encoding="utf-8")
    # systemd units permit repeated keys (e.g. Environment=) and literal % (e.g. CPUQuota=200%).
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # preserve systemd directive casing
    parser.read_string(text)

    multi: dict[str, list[tuple[str, str]]] = {}
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            multi.setdefault(section, [])
        elif "=" in line:
            key, value = line.split("=", 1)
            multi.setdefault(section, []).append((key.strip(), value.strip()))
    return parser, multi, text


def test_systemd_unit_parses_and_targets_the_runner_cli():
    parser, _, _ = _parse_unit()

    assert parser.sections() == ["Unit", "Service", "Install"]
    svc = parser["Service"]
    assert svc["Type"] == "simple"
    assert svc["ExecStart"].endswith("/agents-debate runner --kinds claude_code")
    assert "serve" not in svc["ExecStart"]
    assert "codex" not in svc["ExecStart"]
    assert parser["Install"]["WantedBy"] == "multi-user.target"


def test_systemd_unit_hardens_user_filesystem_cgroup_and_restart_limits():
    parser, _, _ = _parse_unit()
    unit = parser["Unit"]
    svc = parser["Service"]

    assert svc["User"] == "agents-debate" and svc["Group"] == "agents-debate"
    assert svc["UMask"] == "0077"
    assert svc["NoNewPrivileges"] == "true"
    assert svc["PrivateTmp"] == "true"
    assert svc["ProtectSystem"] == "strict"
    assert svc["ProtectHome"] == "read-only"
    assert svc["KillMode"] == "control-group"
    assert svc["OOMPolicy"] == "stop"
    assert svc["Restart"] == "on-failure"
    assert int(svc["TimeoutStopSec"]) >= 15
    assert unit["StartLimitIntervalSec"] == "5min"
    assert unit["StartLimitBurst"] == "3"
    assert svc["MemoryHigh"] == "480M"
    assert svc["MemoryMax"] == "512M"
    assert svc["MemorySwapMax"] == "0"
    assert svc["CPUQuota"] == "200%"
    assert svc["TasksMax"] == "256"


def test_systemd_unit_env_aligns_with_f18_and_read_write_paths_without_inline_secrets():
    parser, multi, text = _parse_unit()
    svc = parser["Service"]

    assert svc["EnvironmentFile"] == "-/etc/agents-debate/agents-debate.env"

    envs = dict(val.split("=", 1) for key, val in multi["Service"] if key == "Environment")
    assert envs["PYTHONUNBUFFERED"] == "1"
    assert envs["XDG_CACHE_HOME"] == "/var/cache/agents-debate"
    assert envs["CLAUDE_CONFIG_DIR"] == "/home/agents-debate/.claude"

    rw_paths = set(svc["ReadWritePaths"].split())
    assert envs["XDG_CACHE_HOME"] in rw_paths
    assert envs["CLAUDE_CONFIG_DIR"] in rw_paths

    # No credentials or model API keys inline in the unit file; F18 variables documented for the env file.
    forbidden_envs = (
        "AD_DSN",
        "AD_RUNNER_DSN",
        "AD_SECRET_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
    )
    for name in forbidden_envs:
        assert name not in envs, f"secret must live in EnvironmentFile, not inline: {name}"
    assert "ANTHROPIC_API_KEY" not in text and "OPENAI_API_KEY" not in text

    for documented in (
        "AD_RUNNER_DSN",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "CLAUDE_CONFIG_DIR",
    ):
        assert documented in text, f"F18 runner setting missing from unit comments: {documented}"

    # Systemd reads EnvironmentFile= as root before dropping privileges; never grant service group read.
    assert "root:root" in text and "0600" in text
    assert "root:agents-debate" not in text and "0640" not in text
    assert "226/NAMESPACE" in text and "drop-in" in text

    guide = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "chmod 600" in guide and "root:root" in guide
    assert "chmod 640" not in guide and "root:agents-debate" not in guide
    assert (
        "install -d -o agents-debate -g agents-debate -m 0700"
        " /var/cache/agents-debate ~agents-debate/.claude" in guide
    )
    assert "226/NAMESPACE" in guide and "drop-in" in guide
