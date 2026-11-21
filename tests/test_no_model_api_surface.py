"""Golden rule 1: no direct model API path and no model API key name (row 3.2)."""

import importlib
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
KEY_NAMES = re.compile(
    r"DebateAgent|MODERATOR_LLM|OPENROUTER_API_KEY|OPENAI_API_KEY|ANTHROPIC_API_KEY|MINIMAX_"
)


@pytest.mark.parametrize(
    "module",
    [
        "agents_debate.agents.debate_agent",
        "agents_debate.agents.persona_agent",
        "agents_debate.agents.structured_agent",
        "agents_debate.core.persona",
        "agents_debate.prompts.structured",
        "agents_debate.prompts.persona_prompts",
        "agents_debate.utils.llm",
        "agents_debate.utils.research",
    ],
)
def test_legacy_direct_api_modules_are_gone(module):
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(module)


def test_debate_config_has_no_model_api_field():
    from agents_debate.core.config import AgentConfig, DebateConfig

    assert not {"ai_provider", "model", "api_key", "flow_control"} & set(DebateConfig.model_fields)
    assert "temperature" not in AgentConfig.model_fields


def test_no_model_api_key_name_in_product_code():
    hits = [
        f"{path.relative_to(ROOT)}:{number}"
        for folder in ("agents_debate", "gui")
        for path in sorted((ROOT / folder).rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if KEY_NAMES.search(line)
    ]
    assert hits == []
