"""Codex CLI provider is available alongside Claude Code CLI."""

from pathlib import Path

import pytest

from agents_debate.providers import create_provider
from agents_debate.providers.codex_provider import CodexProvider

ROOT = Path(__file__).resolve().parents[1]


def test_codex_provider_is_registered_and_uses_cli_read_only():
    provider = CodexProvider()

    assert isinstance(create_provider("codex"), CodexProvider)
    assert provider.sandbox == "read-only"
    with pytest.raises(ValueError, match="read-only"):
        CodexProvider(sandbox="danger-full-access")


def test_provider_docstrings_describe_codex_cli_support():
    sources = (
        "agents_debate/agents/__init__.py",
        "agents_debate/agents/debate_agent.py",
        "agents_debate/agents/provider_agent.py",
        "agents_debate/agents/feishu_provider_agent.py",
        "agents_debate/providers/base.py",
    )
    combined = "\n".join((ROOT / path).read_text(encoding="utf-8") for path in sources)

    assert 'provider_type="claude_code" or "codex"' not in combined
    assert "Codex CLI" in combined


def test_active_user_docs_describe_both_cli_backends():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_zh = (ROOT / "README_zh.md").read_text(encoding="utf-8")
    architecture = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
    pitfalls = (ROOT / "docs/learning/common_pitfalls.md").read_text(encoding="utf-8")

    assert "Codex CLI" in readme
    assert "Codex CLI" in readme_zh
    assert "Codex CLI" in architecture
    assert "Codex CLI" in pitfalls


def test_provider_example_offers_both_cli_backends():
    example = (ROOT / "examples/run_provider_agents.py").read_text(encoding="utf-8")

    assert "Can easily switch to Codex Provider (to be implemented)" not in example
    assert 'choices=["claude_code", "codex"]' in example


def test_documented_commands_do_not_start_codex_without_its_switch():
    """Review F12: Codex is refused unless AD_ENABLE_CODEX=1, so a documented
    `--provider codex` command without the switch exits 1."""
    root = Path(__file__).resolve().parents[1]
    docs = [root / "README.md", root / "README_zh.md", *sorted((root / "docs").glob("*.md"))]
    bad = [
        f"{path.name}: {line.strip()}"
        for path in docs
        for line in path.read_text(encoding="utf-8").splitlines()
        if "--provider codex" in line and "AD_ENABLE_CODEX=1" not in line
    ]
    assert bad == []
