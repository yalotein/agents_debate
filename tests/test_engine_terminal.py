"""What the engine's terminal lines hold (R1 lenses:ADSEC-4, ADENG-2).

A seat name is a host's own text and may hold rich markup's brackets: the engine prints it as
it is. A runner's stdout is the journal, or the service's own log under ``serve --with-runner``:
no speech, no verdict and no seat name reaches it (``providers/base.py``: names stay out of logs).
"""

import threading

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.engine import DebateOrchestrator
from agents_debate.engine.speaker import create_agent_node
from agents_debate.providers import ClaudeCodeProvider
from agents_debate.runner import drive, store
from agents_debate.utils import display
from tests.protocol.test_silent_seat_and_human_footer import Scripted

TAKEN = "Ada[/dim]"  # a closing tag as a seat name: rich refused it as markup


def state_with(name=TAKEN):
    return create_initial_state(
        "Topic?",
        [{"name": name, "stance": "support"}, {"name": "Team [Red]", "stance": "oppose"}],
        {},
    )


def test_the_speaker_line_prints_a_seat_name_with_markup_as_it_is(capsys):
    """ADSEC-4: the seat name sat inside a markup tag, so rich raised and the speech was lost."""
    state = state_with()
    message = create_message(TAKEN, "A speech with [brackets] and a tag.", state)

    display.print_debate_message(message, state)

    out = capsys.readouterr().out
    assert TAKEN in out
    assert "A speech with [brackets] and a tag." in out


def test_the_summary_table_prints_a_seat_name_with_markup_as_it_is(capsys):
    """R1 fixes:ADFIX-10: the summary table still handed the seat's name to rich as markup, so a
    name with a closing tag raised at the end of an in-process debate (ADSEC-4 fixed the
    speech line alone)."""
    display.print_debate_summary(state_with())

    out = capsys.readouterr().out
    assert TAKEN in out and "Team [Red]" in out


def test_a_seat_named_with_markup_keeps_its_speech():
    """ADSEC-4: the line raised inside the seat's node, and the node recorded a failed speech."""
    agent = ProviderAgent(name=TAKEN, persona="p", provider=Scripted("Opening."))

    command = create_agent_node(agent)(state_with())

    message = command.update["messages"][-1]
    assert message["content"] == "Opening."
    assert not (message.get("metadata") or {}).get("speech_failed")


def test_setup_neither_raises_on_such_a_name_nor_prints_any_seat_name(monkeypatch, capsys):
    """ADSEC-4, ADENG-2: the graph's node line held the seat's name; it printed none now."""
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    config = DebateConfig(topic="t", agents=[AgentConfig(name=TAKEN), AgentConfig(name="Bo")])
    graph = DebateOrchestrator(provider_type="claude_code")
    graph.setup(config)
    try:
        assert graph.graph is not None
    finally:
        graph.stop_all_providers()
    out = capsys.readouterr().out
    assert "setup complete" in out.lower()
    assert "Ada" not in out and "Bo" not in out and "[/dim]" not in out


def test_the_runner_keeps_speeches_and_the_verdict_off_its_stdout(monkeypatch, capsys):
    """ADENG-2: ``suppress_debate_content_output()`` was written for this and entered nowhere."""
    seen = {}
    message = create_message(TAKEN, "PRIVATE_SPEECH_TEXT", state_with("Ada"))

    def load(self):
        seen["suppressed"] = display._SUPPRESS_DEBATE_CONTENT.get()
        display.print_debate_message(message)
        display.print_conclusion("PRIVATE_VERDICT_TEXT", 0.5)
        raise store.LeaseLost  # ends this run before the store is asked for anything

    monkeypatch.setattr(drive.Driver, "load", load)
    monkeypatch.setattr(drive.Driver, "watch", lambda self: None)
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())

    driver.run()

    assert seen["suppressed"] is True
    assert capsys.readouterr().out == ""
