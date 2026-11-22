"""Regression tests ensuring private message data never reaches logs."""

from types import SimpleNamespace


from agents_debate.core.state import create_initial_state
from agents_debate.engine.speaker import create_agent_node
from agents_debate import engine as orchestrator_module


def test_agent_node_omits_memory_backend_exception_details(capsys):
    marker = "PRIVATE_MEMORY_DSN_AND_CLAIM_CANARY"

    class Agent:
        name = "Bot_1"
        stance = "support"
        role = "analyst"

        def generate_response(self, _state, memory_context=None):
            return (
                "A routine debate claim.",
                [{"type": "paper", "title": "A cited report", "url": ""}],
            )

    class RaisingMemoryClient:
        enabled = True

        def get_debate_memory_summary(self, _topic):
            return ""

        def record_finding(self, **_kwargs):
            raise RuntimeError(marker)

        def record_citation(self, **_kwargs):
            raise RuntimeError(marker)

    state = create_initial_state(
        "transport policy",
        [{"name": "Bot_1", "stance": "support", "role": "analyst"}],
        {},
    )
    create_agent_node(Agent(), memory_client=RaisingMemoryClient())(state)

    output = capsys.readouterr().out
    assert marker not in output
    assert output.count("exception details omitted") == 2


def test_agent_node_does_not_log_a_room_message_or_its_sender(capsys):
    message_marker = "PRIVATE_ROOM_MESSAGE_CANARY"
    sender_marker = "PRIVATE_SENDER_CANARY"

    class Agent:
        name = "Bot_1"
        stance = "support"
        role = "analyst"

        def generate_response(self, _state, memory_context=None, extra_context=None):
            assert message_marker in extra_context  # the speaker gets it, the log does not
            return "A routine debate claim."

    state = create_initial_state(
        "transport policy",
        [{"name": "Bot_1", "stance": "support", "role": "analyst"}],
        {},
    )
    note = {"id": "i1", "sender": sender_marker, "kind": "question", "text": message_marker}
    create_agent_node(Agent(), room=lambda _seat: [note])(state)

    output = capsys.readouterr().out
    assert message_marker not in output
    assert sender_marker not in output


def test_provider_cleanup_does_not_log_exception_details(capsys):
    marker = "PRIVATE_PROVIDER_PATH_CANARY"

    class Provider:
        def cleanup(self):
            raise RuntimeError(marker)

    orchestrator = orchestrator_module.DebateOrchestrator()
    orchestrator.agents = {"Bot_1": SimpleNamespace(name="Bot_1", provider=Provider())}
    orchestrator.stop_all_providers()

    output = capsys.readouterr().out
    assert marker not in output
    assert "exception details omitted" in output


def test_provider_contract_diagnostic_does_not_log_context_identifier(capsys):
    from agents_debate.providers.base import AgentResult, enforce_agent_result_contract

    marker = "PRIVATE_CONFIGURED_AGENT_NAME"
    invalid_result = AgentResult(success=True, result="", trajectory=[], metadata={})

    enforce_agent_result_contract(invalid_result, context=marker)

    assert marker not in capsys.readouterr().out
