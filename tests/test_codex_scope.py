"""The Codex CLI provider is registered beside Claude Code CLI, and offered nowhere.

Ruling F35 (D6, E13): no Codex debater runs until a Codex read canary prints REFUSED on the
host, whatever ``AD_ENABLE_CODEX`` says, and there is none. So the service, the runner,
``seat`` and the in-process provider all refuse the kind, and every guide that names the switch
says it opens nothing.
"""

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
        "agents_debate/agents/provider_agent.py",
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
    example = (ROOT / "examples/run_provider_debate.py").read_text(encoding="utf-8")

    assert "Can easily switch to Codex Provider (to be implemented)" not in example
    assert 'choices=["claude_code", "codex"]' in example


def test_no_guide_documents_a_codex_command_to_run():
    """Review F12 asked every documented `--provider codex` command to name the switch, which
    then let the provider run (R2 lenses:ADSEC-2). Codex is offered nowhere in this version
    (ruling F35): a guide documents no such command to run, and a line that names one says it
    is refused."""
    root = Path(__file__).resolve().parents[1]
    docs = [root / "README.md", root / "README_zh.md", *sorted((root / "docs").glob("*.md"))]
    bad = [
        f"{path.name}: {line.strip()}"
        for path in docs
        for line in path.read_text(encoding="utf-8").splitlines()
        if "--provider codex" in line and "refused" not in line
    ]
    assert bad == []


#: Every guide and template that names the switch (R2 lenses:ADSEC-2).
GUIDES = (
    "AGENTS.md",
    "CLAUDE.md",
    "README.md",
    "README_zh.md",
    "docs/api.md",
    "docs/installation.md",
    "docs/installation_zh.md",
    "docs/DEPLOYMENT.md",
    "docs/architecture.md",
    "docs/learning/common_pitfalls.md",
    "ENVIRONMENT.md",
    ".env.example",
    "config/secrets.env.example",
)
#: What none of them says again: that the switch alone lets the provider run.
SWITCH_ALONE = (
    "runs only with `AD_ENABLE_CODEX=1`",
    "lets only the in-process",
    "refused unless `AD_ENABLE_CODEX=1`",
    "只在设置了 `AD_ENABLE_CODEX=1` 时运行",
    "且要设置 `AD_ENABLE_CODEX=1`",
)

#: Nor that one face still offers Codex (R3 lenses:ADSEC-5): the in-process engine refuses it too.
STILL_OFFERED = (
    "only in the in-process engine",
    "for the in-process engine",
    "Codex runs in a read-only sandbox",
    "只在进程内引擎中",
    "提供方（进程内引擎）",
)


@pytest.mark.parametrize("guide", GUIDES)
def test_a_guide_that_names_the_switch_says_it_opens_no_codex_debater(guide):
    """R2 lenses:ADSEC-2, TRUTH-2, CRITIC-2: the guides said the in-process CodexProvider runs
    on AD_ENABLE_CODEX=1 alone. Ruling F35: never offered, even with the switch, until a Codex
    read canary prints REFUSED, and there is none. R3 lenses:ADSEC-5: no guide puts Codex back
    into the in-process engine, where it is refused like everywhere else."""
    text = (ROOT / guide).read_text(encoding="utf-8")
    assert "AD_ENABLE_CODEX" in text
    assert "offered nowhere" in text or "一律拒绝" in text  # the one statement, English or Chinese
    for claimed in SWITCH_ALONE + STILL_OFFERED:
        assert claimed not in text, claimed
