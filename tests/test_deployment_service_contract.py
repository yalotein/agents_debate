from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _section_values(text: str, section: str) -> dict[str, str]:
    values = {}
    in_section = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("["):
            in_section = line == f"[{section}]"
        elif in_section and "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key] = value
    return values


def test_systemd_template_has_bounded_process_and_memory_resources():
    unit = (ROOT / "deploy" / "agents-debate.service.example").read_text(encoding="utf-8")
    service = _section_values(unit, "Service")
    unit_values = _section_values(unit, "Unit")

    assert service["MemoryHigh"] == "480M"
    assert service["MemoryMax"] == "512M"
    assert service["MemorySwapMax"] == "0"
    assert service["CPUQuota"] == "200%"
    assert service["TasksMax"] == "256"
    assert service["OOMPolicy"] == "stop"
    assert service["KillMode"] == "control-group"
    assert unit_values["StartLimitIntervalSec"] == "5min"
    assert unit_values["StartLimitBurst"] == "3"


def test_deployment_guide_warns_operators_about_data_and_capacity_limits():
    guide = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")

    assert "agents-debate runner --kinds claude_code" in guide
    assert "no automatic retention limit" in guide
    assert "`MemoryHigh=480M`" in guide
    assert "`MemoryMax=512M`" in guide
    assert "`memory.events`" in guide
    assert "`NRestarts`" in guide
