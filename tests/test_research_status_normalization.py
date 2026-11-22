"""Search activity normalization and message-level persistence contracts."""

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.state import create_initial_state
from agents_debate.engine.speaker import create_agent_node
from agents_debate.providers.base import AgentResult
from agents_debate.providers.research_status import normalize_search_activity
from agents_debate.prompts.provider_rules import (
    DEFAULT_PROVIDER_SYSTEM_RULES,
    get_default_provider_system_rules,
)


def test_search_status_extracts_claude_tool_result_sources():
    trajectory = [
        {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "id": "search-1", "name": "WebSearch"}]},
        },
        {
            "type": "user",
            "message": {
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "search-1",
                        "content": "Found https://example.org/report",
                    }
                ]
            },
        },
    ]

    status = normalize_search_activity(trajectory, enabled=True)

    assert status["status"] == "sources_returned"
    assert status["calls"] == 1
    assert status["sources"][0]["url"] == "https://example.org/report"


def test_search_status_is_unknown_when_enabled_but_no_tool_event_is_observed():
    status = normalize_search_activity([{"type": "assistant", "text": "I searched."}], True)

    assert status == {"enabled": True, "status": "unknown", "calls": 0, "sources": []}


def test_search_status_marks_disabled_without_inspecting_trajectory():
    status = normalize_search_activity(
        [{"type": "web_search_call", "url": "https://example.org"}], False
    )

    assert status == {"enabled": False, "status": "disabled", "calls": 0, "sources": []}


class _SearchProvider:
    def supports_web_research(self):
        return True

    def call_agent(self, instruction, system_prompt=None, work_dir=None):
        return AgentResult(
            success=True,
            result="A considered answer.",
            trajectory=[
                {
                    "type": "web_search_call",
                    "id": "call-1",
                    "status": "completed",
                    "results": [{"title": "Evidence", "url": "https://example.org/evidence"}],
                }
            ],
            metadata={},
        )


def test_agent_rules_are_combined_with_agent_specific_context():
    custom_rules = "Only discuss implementation costs."
    agent = ProviderAgent(
        "Analyst",
        "Economist",
        provider=_SearchProvider(),
        stance="oppose",
        system_rules=custom_rules,
    )

    prompt = agent._build_system_prompt()
    assert custom_rules in prompt
    assert "Analyst" in prompt
    assert "Economist" in prompt
    assert "AGAINST the topic" in prompt


def test_default_rules_match_the_existing_search_on_and_off_wording():
    online_agent = ProviderAgent("Online", "Researcher", provider=_SearchProvider())
    offline_agent = ProviderAgent("Offline", "Researcher", provider=object())

    assert get_default_provider_system_rules(search_enabled=True) == DEFAULT_PROVIDER_SYSTEM_RULES
    assert DEFAULT_PROVIDER_SYSTEM_RULES in online_agent._build_system_prompt()
    assert "No live search tool is enabled" in offline_agent._build_system_prompt()


def test_search_status_is_attached_to_the_matching_speech_message():
    agent = ProviderAgent("Analyst", "Economist", provider=_SearchProvider())
    state = create_initial_state(
        "Should the policy change?",
        agents=[{"name": "Analyst", "stance": "neutral", "role": "Economist"}],
        config={},
    )

    result = create_agent_node(agent)(state)

    research = result.update["messages"][-1]["metadata"]["web_research"]
    assert research["status"] == "sources_returned"
    assert research["sources"][0]["url"] == "https://example.org/evidence"
