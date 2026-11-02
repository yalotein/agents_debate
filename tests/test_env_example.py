import re
from pathlib import Path

from dotenv import dotenv_values


def test_env_example_does_not_enable_optional_credentials_or_integrations():
    values = dotenv_values(".env.example")

    assert set(values) == {
        "DEBATE_DEBUG",
        "WEBHOOK_PORT",
        "WEBHOOK_HOST",
        "DEBATE_CONTROL_TOKEN",
        "DEBATE_TOPIC",
    }
    assert values["DEBATE_CONTROL_TOKEN"] == ""
    assert values["WEBHOOK_HOST"] == "127.0.0.1"


def test_minimax_base_url_example_is_valid_if_uncommented():
    lines = Path(".env.example").read_text(encoding="utf-8").splitlines()
    example = next(line for line in lines if line.startswith("# MINIMAX_BASE_URL="))

    assert example.split("=", 1)[1] == "https://your-minimax-endpoint.example/openai/v1"


def test_literal_environment_reads_are_documented():
    roots = (Path("agents_debate"), Path("gui"), Path("examples"))
    source = "\n".join(
        path.read_text(encoding="utf-8", errors="ignore")
        for root in roots
        for path in root.rglob("*.py")
    )
    patterns = (
        r"(?:os|_os)\.getenv\(\s*['\"]([A-Z][A-Z0-9_]*)",
        r"(?:os|_os)\.environ\.get\(\s*['\"]([A-Z][A-Z0-9_]*)",
        r"(?:os|_os)\.environ\[\s*['\"]([A-Z][A-Z0-9_]*)",
    )
    referenced = set().union(*(set(re.findall(pattern, source)) for pattern in patterns))
    template = Path(".env.example").read_text(encoding="utf-8")
    documented = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]*)\s*=", template, re.MULTILINE))

    assert referenced <= documented
    for name in ("APP_ID", "APP_SECRET", "ENCRYPT_KEY", "VERIFICATION_TOKEN"):
        assert {f"FEISHU_{name}_{index}" for index in range(1, 5)} <= documented


def test_optional_env_template_variables_have_user_facing_documentation():
    template = Path(".env.example").read_text(encoding="utf-8")
    docs = Path("ENVIRONMENT.md").read_text(encoding="utf-8")
    names = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]*)\s*=", template, re.MULTILINE))

    # Numbered Feishu credentials are documented as explicit 1..4 ranges.
    for prefix in (
        "FEISHU_APP_ID",
        "FEISHU_APP_SECRET",
        "FEISHU_ENCRYPT_KEY",
        "FEISHU_VERIFICATION_TOKEN",
    ):
        names.difference_update(f"{prefix}_{index}" for index in range(1, 5))
        assert f"{prefix}_1..4" in docs

    assert all(f"`{name}`" in docs for name in names)


def test_compose_preview_does_not_claim_to_load_the_env_template():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    environment = Path("ENVIRONMENT.md").read_text(encoding="utf-8")

    assert "env_file:" not in compose
    assert "does not load `.env`" in environment
