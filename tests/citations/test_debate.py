"""Citation checks where speeches land: the agent node, a whole debate, the archive and the GUI badge (plan M5.2).

A local threaded http.server stands in for the web — no test touches the internet.
"""

import importlib.util
import socket
from pathlib import Path

import pytest

requests = pytest.importorskip("requests", reason="citation checks need requests")

from agents_debate.core.state import (  # noqa: E402
    create_initial_state,
    create_message,
)
from agents_debate.engine.speaker import create_agent_node  # noqa: E402
from agents_debate.utils.export import DebateExporter  # noqa: E402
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


def test_probe_budget_is_shared_across_a_complete_multi_round_debate(
    tmp_path, monkeypatch, local_url
):
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.core.message_gateway import reset_message_gateway
    from agents_debate.engine import DebateOrchestrator
    from agents_debate.engine import graph as orchestrator_module

    reset_message_gateway()
    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "1")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))

    class MultiRoundCitingAgent:
        def __init__(self, name, stance, offset):
            self.name = name
            self.stance = stance
            self.role = "reviewer"
            self.offset = offset
            self.speeches = 0

        def generate_response(self, state, memory_context=None, extra_context=None):
            start = self.offset + self.speeches * 3
            self.speeches += 1
            resources = [
                resource(f"{local_url}/source-{index}") for index in range(start, start + 3)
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
        "Con": MultiRoundCitingAgent("Con", "oppose", 6),
    }
    orchestrator = DebateOrchestrator(post_speech_delay=0)
    orchestrator.setup(config, prebuilt_agents=agents)
    result = orchestrator.run_debate()

    assert result["success"] is True
    speeches = [message for message in result["state"]["messages"] if message["role"] == "agent"]
    assert len(speeches) == 4
    assert sum(len(message["resources"]) for message in speeches) == 12
    assert checker.requests_sent == 8
    all_resources = [resource for message in speeches for resource in message["resources"]]
    assert sum(resource["verified"] for resource in all_resources) == 8
    assert sum(not resource["verified"] for resource in all_resources) == 4
    assert len([request for request in SEEN_REQUESTS if request[0] == "HEAD"]) == 8


def test_full_offline_debate_survives_citation_failures(tmp_path, monkeypatch, capsys):
    """Network failures are visible, but do not discard a full debate."""
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.core.message_gateway import reset_message_gateway
    from agents_debate.citations.resources import extract_resources_from_text
    from agents_debate.engine import DebateOrchestrator

    reset_message_gateway()
    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "1")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))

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
    orchestrator = DebateOrchestrator(post_speech_delay=0)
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


# --- GUI badge ---


@pytest.fixture(scope="module")
def gui():
    app_path = Path(__file__).resolve().parents[2] / "gui" / "app.py"
    spec = importlib.util.spec_from_file_location("agents_debate_gui_app_citation_test", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_source_badge_is_green_amber_red(gui):
    assert gui.source_badge({"verified": True, "format_valid": True}) == (
        "🟢",
        "URL responded (not fact-checked)",
    )
    assert gui.source_badge({"verified": False, "format_valid": True}) == (
        "🟡",
        "Format checked only (not fetched)",
    )
    assert gui.source_badge({"verified": False, "format_valid": False}) == (
        "🔴",
        "Malformed locator",
    )
    assert gui.source_badge({"verified": True, "format_valid": False}) == (
        "🔴",
        "Malformed locator",
    )
    assert gui.source_badge({"verified": True, "format_valid": True}, "中文") == (
        "🟢",
        "URL 响应正常（非事实核验）",
    )
    assert gui.source_badge({"verified": False, "format_valid": True}, "中文") == (
        "🟡",
        "仅格式检查（未访问）",
    )
    assert gui.LANGUAGES["中文"].keys() == gui.LANGUAGES["English"].keys()
    assert "不代表观点一致" in gui.LANGUAGES["中文"]["round_overlap_help"]
    assert "not agreement" in gui.LANGUAGES["English"]["round_overlap_help"]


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


def test_archive_reload_renders_source_verification_levels(tmp_path, monkeypatch, gui):
    from contextlib import nullcontext
    from types import SimpleNamespace

    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    state = create_initial_state(
        "Persisted citation states",
        [{"name": "Agent", "stance": "support", "role": "reviewer"}],
        {},
    )
    state["messages"] = [
        create_message(
            "Agent",
            "Three citations at distinct verification levels.",
            state,
            resources=[
                resource("https://example.com/verified", title="Verified", verified=True),
                resource("https://example.com/format", title="Format only", verified=False),
                resource("malformed", title="Malformed", verified=False, format_valid=False),
            ],
        )
    ]
    archive_path = DebateExporter.export_to_json(state)
    archived = gui._load_archived_result(archive_path)
    assert archived is not None
    assert archived["summary"]["consensus_measured"] is False

    calls = []

    class FakeStreamlit:
        session_state = SimpleNamespace(
            language="English",
            archive_save_error=False,
            debate_result=archived,
            debate_finished=True,
        )

        def columns(self, count):
            return [nullcontext() for _ in range(count)]

        def expander(self, *_args, **_kwargs):
            calls.append(("expander", *_args))
            return nullcontext()

        def button(self, *_args, **_kwargs):
            return False

        def __getattr__(self, name):
            return lambda *args, **_kwargs: calls.append((name, *args))

    monkeypatch.setattr(gui, "_scan_archived_debates", lambda: ([], 0))
    fake_streamlit = FakeStreamlit()
    monkeypatch.setattr(gui, "st", fake_streamlit)
    gui.page_result()

    rendered = [args[0] for name, *args in calls if name in {"caption", "markdown"}]
    assert any(
        call[0] == "metric" and call[1:3] == ("Round vocabulary overlap", "n/a") for call in calls
    )
    assert any(call[0] == "expander" and "📚 Cited sources (3)" in call[1] for call in calls)
    assert any(
        "🟢 Verified · URL responded (not fact-checked) · https://example.com/verified" in text
        for text in rendered
    )
    assert any(
        "🟡 Format only · Format checked only (not fetched) · https://example.com/format" in text
        for text in rendered
    )
    assert any("🔴 Malformed · Malformed locator · malformed" in text for text in rendered)


def test_disabled_checking_stays_unverified_through_debate_archive_and_badge(
    tmp_path, monkeypatch, gui
):
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.engine import DebateOrchestrator
    from agents_debate.engine import graph as orchestrator_module

    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))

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
    orchestrator = DebateOrchestrator(post_speech_delay=0)
    orchestrator.setup(config, prebuilt_agents=agents)
    result = orchestrator.run_debate()

    assert result["success"] is True
    assert result["export_path"]
    assert all(
        resource["verified"] is False
        for message in result["state"]["messages"]
        for resource in message.get("resources", [])
    )
    archived = gui._load_archived_result(result["export_path"])
    assert archived is not None
    resources = gui.result_resources(archived)
    assert len(resources) == 2
    assert all(item["verified"] is False for item in resources)
    assert all(
        gui.source_badge(item) == ("🟡", "Format checked only (not fetched)") for item in resources
    )
