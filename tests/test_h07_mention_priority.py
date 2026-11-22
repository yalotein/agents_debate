"""H07: queued @mentions take priority and receive the next speech slot."""

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.engine.speaker import create_agent_node
from agents_debate.engine.moderator import ModeratorNode
from agents_debate.engine.termination import round_complete
from agents_debate.providers.base import AgentResult


class RecordingProvider:
    def __init__(self, reply="I will address the mention."):
        self.instructions = []
        self.reply = reply

    def call_agent(self, instruction, system_prompt=None, **_kwargs):
        self.instructions.append(instruction)
        return AgentResult(
            success=True,
            result=self.reply,
            trajectory=[],
            metadata={},
        )


class RecordingMemory:
    enabled = True

    def __init__(self):
        self.findings = []
        self.citations = []

    def get_debate_memory_summary(self, _topic=None):
        return ""

    def record_finding(self, **finding):
        self.findings.append(finding)
        return True

    def record_citation(self, **citation):
        self.citations.append(citation)
        return True


def test_mentioned_agent_is_selected_next_and_receives_mention_context():
    gateway = MessageGateway()
    provider = RecordingProvider()
    mentioned = ProviderAgent("Bot_3", "Reviewer", provider)
    state = create_initial_state(
        "routing",
        agents=[
            {"name": "Bot_1", "stance": "support"},
            {"name": "Bot_2", "stance": "neutral"},
            {"name": "Bot_3", "stance": "oppose"},
        ],
        config={},
    )
    state["current_speaker"] = "Bot_1"
    state["current_round"] = 1
    state["messages"] = [create_message(agent_name="Bot_1", content="Opening speech", state=state)]
    gateway.request_human_intervention("Please address the cost estimate.", target_agent="Bot_3")

    selection = ModeratorNode(message_gateway=gateway)._select_next_speaker(state)
    assert selection.goto == "agent_Bot_3"
    assert selection.update["current_speaker"] == "Bot_3"
    state.update(selection.update)

    reply = create_agent_node(mentioned, message_gateway=gateway)(state)
    assert len(provider.instructions) == 1
    assert "Please address the cost estimate." in provider.instructions[0]
    assert reply.update["agents"]["Bot_3"]["speaks_count"] == 1
    assert reply.update["messages"][-1]["agent_name"] == "Bot_3"
    assert gateway.has_pending_messages("Bot_3") is False

    state.update(reply.update)
    assert round_complete(state) is False
    next_selection = ModeratorNode(message_gateway=gateway)._select_next_speaker(state)
    assert next_selection.goto == "agent_Bot_2"
    assert next_selection.update["current_speaker"] == "Bot_2"


def test_mentioned_ai_speech_and_citations_are_persisted_to_memory():
    reply = "Costs need review. DOI: 10.1038/s41586-024-12345-6"
    gateway = MessageGateway()
    agent = ProviderAgent("Bot_3", "Reviewer", RecordingProvider(reply), stance="oppose")
    memory = RecordingMemory()
    state = create_initial_state(
        "Should solar investment increase?",
        agents=[{"name": "Bot_3", "stance": "oppose"}],
        config={},
    )
    gateway.request_human_intervention("Please address the cost estimate.", target_agent="Bot_3")

    result = create_agent_node(agent, memory_client=memory, message_gateway=gateway)(state)

    assert len(memory.findings) == 1
    assert memory.findings[0] == {
        "claim": reply,
        "agent_name": "Bot_3",
        "stance": "oppose",
        "status": "claimed",
    }
    assert len(memory.citations) == 1
    assert memory.citations[0]["citation_source"] == ("https://doi.org/10.1038/s41586-024-12345-6")
    assert memory.citations[0]["citation_type"] == "document"
    assert result.update["messages"][-1]["content"] == reply
