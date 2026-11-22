"""Citation checks where speeches land: the agent node and a whole debate (plan M5.2).

A local threaded http.server stands in for the web — no test touches the internet.
"""

import socket
from pathlib import Path

import pytest

requests = pytest.importorskip("requests", reason="citation checks need requests")

from agents_debate.core.state import (  # noqa: E402
    create_initial_state,
)
from agents_debate.engine.speaker import create_agent_node  # noqa: E402
from agents_debate.utils.citation_check import (  # noqa: E402
    CitationChecker,
)
from tests.citations.support import (  # noqa: E402
    SEEN_REQUESTS,
    resource,
)

# --- wiring: resources are checked where the speech lands ---


class CitingAgent:
    name = "Bot_1"
    stance = "support"
    role = "Proponent"

    def __init__(self, resources):
        self.resources = resources

    def generate_response(self, state, memory_context=None, extra_context=None):
        return "a cited claim", self.resources


def run_speech(agent, checker):
    state = create_initial_state(
        "citation checking", [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
    )
    node = create_agent_node(agent, citation_checker=checker)
    result = node(state)
    return [m for m in result.update["messages"] if m["agent_name"] == "Bot_1"][-1]


def test_agent_node_verifies_resources_as_they_land(local_url):
    agent = CitingAgent(
        [
            resource(f"{local_url}/ok", title="live source"),
            resource(f"{local_url}/missing", title="dead source"),
        ]
    )
    reply = run_speech(agent, CitationChecker(allow_private_networks=True))
    by_title = {r["title"]: r for r in reply["resources"]}
    assert by_title["live source"]["verified"] is True
    assert by_title["dead source"]["verified"] is False


def test_no_checker_leaves_the_old_honest_default():
    reply = run_speech(CitingAgent([resource("https://example.com/x")]), None)
    assert reply["resources"][0]["verified"] is False


def test_checker_crash_never_blocks_the_speech():
    class BrokenChecker:
        def check_resources(self, resources):
            raise RuntimeError("checker bug")

    reply = run_speech(CitingAgent([resource("https://example.com/x")]), BrokenChecker())
    assert "cited claim" in reply["content"]
    assert reply["resources"][0]["verified"] is False


def test_probe_budget_holds_per_speech_across_a_complete_multi_round_debate(
    tmp_path, monkeypatch, local_url
):
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.engine import DebateOrchestrator
    from agents_debate.engine import graph as orchestrator_module

    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "1")

    class MultiRoundCitingAgent:
        def __init__(self, name, stance, offset):
            self.name = name
            self.stance = stance
            self.role = "reviewer"
            self.offset = offset
            self.speeches = 0

        def generate_response(self, state, memory_context=None, extra_context=None):
            start = self.offset + self.speeches * 5
            self.speeches += 1
            resources = [
                resource(f"{local_url}/source-{index}") for index in range(start, start + 5)
            ]
            return "A synthetic citation-heavy speech.", resources

    checker = CitationChecker(allow_private_networks=True)
    monkeypatch.setattr(
        orchestrator_module.citation_check, "citation_checking_enabled", lambda: True
    )
    monkeypatch.setattr(orchestrator_module.citation_check, "CitationChecker", lambda: checker)

    config = DebateConfig(
        topic="Does a two-round local fixture preserve a shared citation budget?",
        agents=[
            AgentConfig(name="Pro", stance="support", role="proponent"),
            AgentConfig(name="Con", stance="oppose", role="reviewer"),
        ],
        termination=TerminationConfig(max_rounds=2),
    )
    agents = {
        "Pro": MultiRoundCitingAgent("Pro", "support", 0),
        "Con": MultiRoundCitingAgent("Con", "oppose", 10),
    }
    orchestrator = DebateOrchestrator()
    orchestrator.setup(config, prebuilt_agents=agents)
    result = orchestrator.run_debate()

    assert result["success"] is True
    speeches = [message for message in result["state"]["messages"] if message["role"] == "agent"]
    assert len(speeches) == 4
    assert sum(len(message["resources"]) for message in speeches) == 20
    assert checker.requests_sent == 16  # 4 per speech
    for message in speeches:  # the fifth link of each speech is over its budget: not checked
        assert [r["verified"] for r in message["resources"]] == [True] * 4 + [None]
    assert len([request for request in SEEN_REQUESTS if request[0] == "HEAD"]) == 16


def test_full_offline_debate_survives_citation_failures(tmp_path, monkeypatch, capsys):
    """Network failures are visible, but do not discard a full debate."""
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.citations.resources import extract_resources_from_text
    from agents_debate.engine import DebateOrchestrator

    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "1")

    class DoiCitingAgent:
        role = "fixture debater"

        def __init__(self, name, stance):
            self.name = name
            self.stance = stance

        def generate_response(self, state, memory_context=None, extra_context=None):
            text = (
                "A limited library-hours pilot could be considered, but this is a hypothesis, "
                "not verified data. DOI: 10.1234/offline.1"
            )
            return text, extract_resources_from_text(text)

    from agents_debate.engine import graph as orchestrator_module

    dns_attempts = []

    def fail_dns(host, port, *args, **kwargs):
        dns_attempts.append(host)
        raise socket.gaierror("simulated offline DNS outage")

    checker = CitationChecker()
    monkeypatch.setattr(socket, "getaddrinfo", fail_dns)
    monkeypatch.setattr(
        orchestrator_module.citation_check, "citation_checking_enabled", lambda: True
    )
    monkeypatch.setattr(orchestrator_module.citation_check, "CitationChecker", lambda: checker)

    config = DebateConfig(
        topic="Should a neighborhood library pilot one late opening?",
        agents=[
            AgentConfig(name="Access Advocate", stance="support", role="access advocate"),
            AgentConfig(name="Operations Reviewer", stance="oppose", role="cost reviewer"),
        ],
        termination=TerminationConfig(max_rounds=1),
    )
    agents = {
        "Access Advocate": DoiCitingAgent("Access Advocate", "support"),
        "Operations Reviewer": DoiCitingAgent("Operations Reviewer", "oppose"),
    }
    orchestrator = DebateOrchestrator()
    orchestrator.setup(config, prebuilt_agents=agents)
    result = orchestrator.run_debate()

    assert result["success"] is True
    state = result["state"]
    speeches = [message for message in state["messages"] if message["role"] == "agent"]
    assert {message["agent_name"] for message in speeches} == {
        "Access Advocate",
        "Operations Reviewer",
    }
    assert len(speeches) == 2
    assert all(message["resources"][0]["verified"] is False for message in speeches)
    assert any(message["agent_name"] == "Judge" for message in state["messages"])

    output = capsys.readouterr().out
    assert "Citation existence checks on" in output
    assert dns_attempts == ["doi.org"]
    assert checker.requests_sent == 1  # the shared DOI cache prevents a second lookup


def test_bilingual_citation_docs_preserve_export_status_semantics():
    root = Path(__file__).resolve().parents[2]
    english = (root / "docs" / "resource_citations.md").read_text(encoding="utf-8")
    chinese = (root / "docs" / "resource_citations_zh.md").read_text(encoding="utf-8")

    for document in (english, chinese):
        assert "verified" in document
        assert "format_valid" in document
        assert "JSON" in document
    assert "not a check of the cited content" in english
    assert "不等于核实引用内容或事实" in chinese


def test_disabled_checking_stays_unverified_through_the_debate(monkeypatch):
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.engine import DebateOrchestrator
    from agents_debate.engine import graph as orchestrator_module

    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")

    def unexpected_checker():
        raise AssertionError("disabled existence checking must not create a checker")

    class NamedCitingAgent(CitingAgent):
        def __init__(self, name, stance, resources):
            super().__init__(resources)
            self.name = name
            self.stance = stance
            self.role = "fixture debater"

    monkeypatch.setattr(orchestrator_module.citation_check, "CitationChecker", unexpected_checker)
    agents = {
        "Pro": NamedCitingAgent(
            "Pro",
            "support",
            [resource("https://example.com/disabled", title="not fetched", format_valid=True)],
        ),
        "Con": NamedCitingAgent(
            "Con",
            "oppose",
            [resource("https://example.com/also-disabled", title="also not fetched")],
        ),
    }
    config = DebateConfig(
        topic="Are disabled citation checks honestly represented?",
        agents=[
            AgentConfig(name="Pro", stance="support", role="proponent"),
            AgentConfig(name="Con", stance="oppose", role="reviewer"),
        ],
        termination=TerminationConfig(max_rounds=1),
    )
    orchestrator = DebateOrchestrator()
    orchestrator.setup(config, prebuilt_agents=agents)
    result = orchestrator.run_debate()

    assert result["success"] is True
    assert all(
        resource["verified"] is False
        for message in result["state"]["messages"]
        for resource in message.get("resources", [])
    )
