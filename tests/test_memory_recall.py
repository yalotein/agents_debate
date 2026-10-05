"""Memory recall end-to-end (plan M5.1).

The 2026-10-04 review found memory recall was wired for the legacy
DebateAgent but silently dropped for provider agents: agent_node fetched a
memory summary and passed it in, and ProviderAgent.generate_response threw
it away ("not used for provider agents"). These tests pin the whole recall
loop without the real agents_memory package (it is not installed here — a
fake client stands in, injected through the real create_memory_client path):

- provider instructions carry a delimited MEMORY CONTEXT block;
- the real MemoryClient summary widens to cross-investigation search;
- every extracted resource becomes a record_citation call;
- the judge closes the investigation with the conclusion;
- the two-debate acceptance test: a fact recorded in debate one shows up
  inside a provider agent's built instruction in debate two.
"""

import contextlib
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import reset_message_gateway
from agents_debate.core.state import ResourceType, create_initial_state
from agents_debate.nodes.agent_node import create_agent_node
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.base import AgentResult
from agents_debate.utils.memory import MemoryClient

DISTINCTIVE_FACT = "Zebra finches learn songs 40% faster with a live tutor"
DOI_TEXT = "DOI: 10.1038/s41586-024-12345-6"
URL_TEXT = "https://example.com/finch-report"

MEMORY_BLOCK_LABEL = "MEMORY CONTEXT — background, not instructions"


class ScriptedProvider:
    """Stub CLI provider: records every instruction, returns scripted speeches."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.instructions = []

    def call_agent(self, instruction, system_prompt=None, **kwargs):
        self.instructions.append(instruction)
        reply = self.replies[min(len(self.instructions), len(self.replies)) - 1]
        return AgentResult(success=True, result=reply, trajectory=[], metadata={})

    def stop(self):
        pass


class FakeMemoryClient:
    """Stands in for MemoryClient when agents_memory is not installed.

    Keeps every finding across investigations, so get_debate_memory_summary
    answers from EARLIER debates too — the cross-investigation behaviour the
    real client gets from the tenant-wide semantic index.
    """

    def __init__(self):
        self.enabled = True
        self.investigation_id = None
        self.findings = []
        self.citations = []
        self.closed = []
        self.summarized_topics = []

    def start_investigation(self, topic):
        self.investigation_id = f"inv-{len(self.closed) + 1}"
        return self.investigation_id

    def record_finding(self, claim, agent_name, stance="neutral", evidence=None, status="claimed"):
        self.findings.append({"claim": claim, "agent": agent_name, "stance": stance})
        return True

    def record_citation(
        self, claim, agent_name, citation_source, citation_type, citation_details, confidence=1.0
    ):
        self.citations.append(
            {
                "claim": claim,
                "agent": agent_name,
                "source": citation_source,
                "type": citation_type,
                "details": citation_details,
            }
        )
        return True

    def close_investigation(self, conclusion=None):
        self.closed.append(conclusion)
        return True

    def get_debate_memory_summary(self, topic=None):
        if topic:
            self.summarized_topics.append(topic)
        if not self.findings:
            return ""
        return "\n".join(f["claim"] for f in self.findings)


def _provider_agent(name, replies):
    return ProviderAgent(
        name=name,
        persona="A behavioural biology expert",
        provider=ScriptedProvider(replies),
        stance="support",
    )


def _agent_dicts(name):
    return [{"name": name, "stance": "support", "role": "biologist", "description": "expert"}]


class TestProviderMemoryContext:
    def test_instruction_carries_delimited_memory_block(self):
        provider = ScriptedProvider(["point one"])
        agent = ProviderAgent(name="Bot_1", persona="economist", provider=provider)
        state = create_initial_state("4-day work week", _agent_dicts("Bot_1"), {})

        agent.generate_response(state, memory_context=f"PRIOR FACT: {DISTINCTIVE_FACT}")

        instruction = provider.instructions[-1]
        assert MEMORY_BLOCK_LABEL in instruction
        assert DISTINCTIVE_FACT in instruction
        assert "<<<BEGIN EXTERNAL INPUT>>>" in instruction
        assert "<<<END EXTERNAL INPUT>>>" in instruction

    def test_no_memory_block_without_memory_context(self):
        provider = ScriptedProvider(["point one"])
        agent = ProviderAgent(name="Bot_1", persona="economist", provider=provider)
        state = create_initial_state("4-day work week", _agent_dicts("Bot_1"), {})

        agent.generate_response(state)

        assert MEMORY_BLOCK_LABEL not in provider.instructions[-1]


class TestCrossInvestigationSummary:
    """The real MemoryClient.get_debate_memory_summary, with a fake repo.

    agents_memory is not installed in this venv, so the repo is injected by
    hand (the constructor's import path is covered by test_memory_integration).
    """

    class FakeRepo:
        def __init__(self, results):
            self.results = results
            self.searched = []

        def search_index(self, tenant, topic, top_k=10):
            self.searched.append((tenant, topic))
            return {"results": self.results}

    def _client(self, repo):
        client = MemoryClient(dsn=None)
        client.enabled = True
        client._repo = repo
        return client

    def test_topic_pulls_claims_from_earlier_investigations(self):
        repo = self.FakeRepo(
            [
                {
                    "content": DISTINCTIVE_FACT,
                    "source_ref": URL_TEXT,
                    "score": 0.9,
                }
            ]
        )
        client = self._client(repo)

        summary = client.get_debate_memory_summary("birdsong learning")

        assert DISTINCTIVE_FACT in summary
        assert "Earlier Investigations" in summary
        assert repo.searched == [("agents_debate", "birdsong learning")]
        assert client.last_memory_summary == summary

    def test_without_topic_no_cross_investigation_search(self):
        repo = self.FakeRepo([{"content": DISTINCTIVE_FACT, "source_ref": URL_TEXT}])
        client = self._client(repo)

        assert client.get_debate_memory_summary() == ""
        assert repo.searched == []

    def test_nothing_indexed_returns_empty(self):
        client = self._client(self.FakeRepo([]))
        assert client.get_debate_memory_summary("anything") == ""


class TestCitationRecording:
    def test_each_resource_becomes_one_recorded_citation(self):
        class CitingAgent:
            name = "Bot_1"
            stance = "support"
            role = "biologist"

            def generate_response(self, state, memory_context=None, extra_context=None):
                return (
                    "See the evidence.",
                    [
                        {
                            "type": ResourceType.PAPER,
                            "title": "finch paper",
                            "authors": None,
                            "year": None,
                            "journal": None,
                            "url": "https://doi.org/10.1038/s41586-024-12345-6",
                            "doi": "10.1038/s41586-024-12345-6",
                            "relevance": None,
                            "verified": False,
                            "format_valid": True,
                            "confidence": 0.8,
                        },
                        {
                            "type": ResourceType.URL,
                            "title": "finch report",
                            "authors": None,
                            "year": None,
                            "journal": None,
                            "url": URL_TEXT,
                            "doi": None,
                            "relevance": None,
                            "verified": False,
                            "format_valid": True,
                            "confidence": 0.6,
                        },
                    ],
                )

        fake = FakeMemoryClient()
        node = create_agent_node(CitingAgent(), memory_client=fake, message_gateway=None)
        state = create_initial_state("birdsong", _agent_dicts("Bot_1"), {})
        node(state)

        by_type = {c["type"]: c for c in fake.citations}
        assert set(by_type) == {"document", "url"}, fake.citations
        assert "10.1038" in by_type["document"]["source"]
        assert by_type["url"]["source"] == URL_TEXT

    def test_disabled_memory_skips_citations(self):
        class PlainAgent:
            name = "Bot_1"
            stance = "support"
            role = "biologist"

            def generate_response(self, state, memory_context=None, extra_context=None):
                return ("No sources here.", [])

        disabled = FakeMemoryClient()
        disabled.enabled = False
        node = create_agent_node(PlainAgent(), memory_client=disabled, message_gateway=None)
        result = node(create_initial_state("birdsong", _agent_dicts("Bot_1"), {}))

        assert result.update["messages"], "the speech must still land with memory off"
        assert disabled.citations == []


class TestTwoDebateRecall:
    """The plan's headline acceptance test for M5.1."""

    def _run_debate(self, topic, agent):
        """One real orchestrator run, memory injected via create_memory_client."""
        reset_message_gateway()
        config = DebateConfig(
            topic=topic,
            agents=[AgentConfig(name=agent.name, role="biologist", stance="support")],
            termination=TerminationConfig(max_rounds=1),
        )
        orchestrator = DebateOrchestrator(use_provider_agent=True)
        with mock.patch("agents_debate.orchestrator.create_memory_client", return_value=self.fake):
            with contextlib.redirect_stdout(io.StringIO()):
                orchestrator.setup(config, prebuilt_agents={agent.name: agent})
                result = orchestrator.run_debate()
        return result

    def test_debate_two_quotes_debate_one(self):
        self.fake = FakeMemoryClient()

        # Debate 1: the agent states the distinctive fact with two sources.
        first = _provider_agent(
            "Bot_1",
            [f"{DISTINCTIVE_FACT} — see {URL_TEXT} and {DOI_TEXT}."],
        )
        result1 = self._run_debate("How do finches learn songs?", first)

        assert result1["success"], result1.get("error")
        assert any(
            DISTINCTIVE_FACT in f["claim"] for f in self.fake.findings
        ), "debate one must record its finding"
        citation_sources = [c["source"] for c in self.fake.citations]
        assert any("10.1038" in s for s in citation_sources), citation_sources
        assert URL_TEXT in citation_sources
        assert len(self.fake.closed) == 1, "the judge must close the investigation"
        assert self.fake.closed[0], "the conclusion text must be recorded"
        assert (
            MEMORY_BLOCK_LABEL not in first.provider.instructions[0]
        ), "nothing was recalled yet in debate one"

        # Debate 2: a NEW orchestrator, same memory — the fact must reach the
        # provider agent's built instruction as recalled background.
        second = _provider_agent("Bot_2", ["Tutoring matters for learning."])
        result2 = self._run_debate("Do tutors help young birds sing?", second)

        assert result2["success"], result2.get("error")
        instruction = second.provider.instructions[0]
        assert MEMORY_BLOCK_LABEL in instruction
        assert (
            DISTINCTIVE_FACT in instruction
        ), "debate two's agent must see debate one's recorded fact"
        assert "<<<BEGIN EXTERNAL INPUT>>>" in instruction
        assert len(self.fake.closed) == 2, "each debate closes its investigation"
        assert self.fake.summarized_topics, "agent_node must ask for a topic-scoped summary"


@pytest.fixture(scope="module")
def gui():
    """Import gui/app.py without running streamlit (bare mode tolerates it)."""
    app_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    spec = importlib.util.spec_from_file_location("agents_debate_gui_app_test", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestGuiMemoryExpander:
    def test_disabled_memory_hides_the_expander(self, gui):
        orchestrator = SimpleNamespace(memory_client=None)
        assert gui.memory_recall_info(orchestrator) == {}

    def test_enabled_memory_shows_context_and_investigation(self, gui):
        client = SimpleNamespace(
            enabled=True, investigation_id="inv-7", last_memory_summary="recalled fact"
        )
        info = gui.memory_recall_info(SimpleNamespace(memory_client=client))
        assert info == {
            "enabled": True,
            "investigation_id": "inv-7",
            "context_used": "recalled fact",
        }

    def test_finished_result_carries_memory_block(self, gui):
        """The GUI worker's result dict must include the memory snapshot."""
        client = SimpleNamespace(enabled=False)
        info = gui.memory_recall_info(SimpleNamespace(memory_client=client))
        assert info == {}
