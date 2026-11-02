"""Codex stays explicitly unsupported until an implementation is shipped."""

from pathlib import Path

import pytest

from agents_debate.providers import create_provider
from agents_debate.providers.codex_provider import CodexProvider

ROOT = Path(__file__).resolve().parents[1]


def test_codex_provider_is_a_nonfunctional_reserved_stub():
    provider = CodexProvider()

    assert provider.is_available() is False
    result = provider.call_agent("instruction")
    assert result.success is False
    assert "not yet implemented" in result.error.lower()

    with pytest.raises(ValueError, match="not implemented"):
        create_provider("codex")


def test_provider_docstrings_do_not_recommend_codex_as_implemented():
    sources = (
        "agents_debate/agents/__init__.py",
        "agents_debate/agents/debate_agent.py",
        "agents_debate/agents/provider_agent.py",
        "agents_debate/agents/feishu_provider_agent.py",
        "agents_debate/providers/base.py",
    )
    combined = "\n".join((ROOT / path).read_text(encoding="utf-8") for path in sources)

    assert 'provider_type="claude_code" or "codex"' not in combined
    assert "Claude Code or Codex" not in combined
    assert "claude_code, codex, etc." not in combined
    assert "Codex remains a reserved" in combined


def test_active_user_docs_only_mark_codex_as_future_or_reserved():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_zh = (ROOT / "README_zh.md").read_text(encoding="utf-8")
    architecture = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
    pitfalls = (ROOT / "docs/learning/common_pitfalls.md").read_text(encoding="utf-8")

    assert "v0.2 — richer memory retrieval, Codex CLI provider" in readme
    assert "v0.2 — 更丰富的记忆检索、Codex CLI provider" in readme_zh
    assert "`CodexProvider` — stub, reserved." in architecture
    assert "**Provider**: Claude Code CLI only; Codex is reserved and unsupported" in pitfalls


def test_provider_example_does_not_present_codex_as_implemented():
    example = (ROOT / "examples/run_provider_agents.py").read_text(encoding="utf-8")

    assert "Can easily switch to Codex Provider (to be implemented)" in example
