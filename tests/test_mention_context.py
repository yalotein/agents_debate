"""The @mention reply must see the mention and carry extracted resources.

Review 2026-10-04 H-05/M-38: agent_node built a context prompt, stored it in
temp_state["context"] that no agent class read, and dropped the resources the
agent returned. The mentioned agent answered blind.
"""

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import (
    get_message_gateway,
    reset_message_gateway,
)
from agents_debate.core.state import create_initial_state
from agents_debate.nodes.agent_node import create_agent_node
from agents_debate.providers.base import AgentResult


class RecordingProvider:
    """Stub CLI provider that records every instruction it receives."""

    def __init__(self):
        self.instructions = []

    def call_agent(self, instruction, system_prompt=None, **kwargs):
        self.instructions.append(instruction)
        return AgentResult(
            success=True,
            result="Cost is the concern — see DOI: 10.1038/s41586-024-12345-6.",
            trajectory=[],
            metadata={},
        )

    def stop(self):
        pass


def _agent_and_state():
    provider = RecordingProvider()
    agent = ProviderAgent(
        name="Bot_1",
        persona="An economics expert",
        provider=provider,
        stance="support",
        background="labor economics",
    )
    agent_dicts = [
        {
            "name": "Bot_1",
            "stance": "support",
            "role": "Proponent",
            "description": "economics expert",
        }
    ]
    state = create_initial_state("Should we adopt a 4-day work week?", agent_dicts, {})
    return agent, provider, state


def test_mention_reply_prompt_contains_the_mention_text():
    reset_message_gateway()
    gateway = get_message_gateway()
    agent, provider, state = _agent_and_state()

    gateway.queue_message_for_agent(
        "Bot_1", {"content": "What about the cost?", "sender_id": "Alice"}
    )

    node = create_agent_node(agent, memory_client=None, message_gateway=gateway)
    result = node(state)

    assert provider.instructions, "the mentioned agent must have been called"
    assert any(
        "What about the cost?" in i for i in provider.instructions
    ), "the mention text must reach the generating prompt"
    assert any("Alice" in i for i in provider.instructions), "the sender must reach the prompt"

    new_messages = result.update["messages"]
    reply = [m for m in new_messages if m["agent_name"] == "Bot_1"][-1]
    assert "cost" in reply["content"].lower()


def test_mention_reply_carries_extracted_resources():
    reset_message_gateway()
    gateway = get_message_gateway()
    agent, provider, state = _agent_and_state()

    gateway.queue_message_for_agent("Bot_1", {"content": "Sources?", "sender_id": "Bob"})

    node = create_agent_node(agent, memory_client=None, message_gateway=gateway)
    result = node(state)

    new_messages = result.update["messages"]
    reply = [m for m in new_messages if m["agent_name"] == "Bot_1"][-1]
    assert reply.get("resources"), "the mention reply must carry its extracted resources"
    assert any("10.1038" in (r.get("doi") or "") for r in reply["resources"])
    assert all(r["verified"] is False for r in reply["resources"])


def test_second_queued_note_does_not_turn_the_mention_reply_into_a_canned_speech():
    """Review F1: a second queued interrupt made the pre-call check abort the
    mention reply, and agent_node recorded a canned acknowledgement instead."""
    reset_message_gateway()
    gateway = get_message_gateway()
    agent, provider, state = _agent_and_state()
    agent.message_gateway = gateway
    gateway.request_human_intervention("first note", target_agent="Bot_1")
    gateway.request_human_intervention("second note", target_agent="Bot_1")

    result = create_agent_node(agent, memory_client=None, message_gateway=gateway)(state)

    assert len(provider.instructions) == 1
    replies = [m for m in result.update["messages"] if m["agent_name"] == "Bot_1"]
    assert len(replies) == 1 and "cost" in replies[0]["content"].lower()
    assert "second note" in gateway.check_interrupt()["message"]


def test_aborted_mention_reply_is_discarded_and_keeps_the_human_note():
    reset_message_gateway()
    gateway = get_message_gateway()
    agent, provider, state = _agent_and_state()

    def aborted(**_kw):
        raise RuntimeError("speech aborted by interrupt")

    agent.generate_response = lambda *a, **kw: aborted()
    gateway.request_human_intervention("first note", target_agent="Bot_1")

    result = create_agent_node(agent, memory_client=None, message_gateway=gateway)(state)

    authors = [m["agent_name"] for m in result.update["messages"]]
    assert authors == ["Human"]
    assert "agents" not in result.update  # no speech counted


def test_every_queued_note_gets_its_own_reply():
    """NEW-007: the first reply must not clear the second note from the queue."""
    reset_message_gateway()
    gateway = get_message_gateway()
    agent, provider, state = _agent_and_state()
    agent.message_gateway = gateway
    gateway.request_human_intervention("first note", target_agent="Bot_1")
    gateway.request_human_intervention("second note", target_agent="Bot_1")
    node = create_agent_node(agent, memory_client=None, message_gateway=gateway)

    node(state)
    assert gateway.has_pending_messages("Bot_1"), "the second note must stay queued"
    node(state)

    assert len(provider.instructions) == 2
    assert "first note" in provider.instructions[0]
    assert "second note" in provider.instructions[1]
    assert not gateway.has_pending_messages("Bot_1")
