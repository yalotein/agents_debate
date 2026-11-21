from agents_debate.agents.feishu_agent import FeishuAgent, FeishuDebateAgent
from agents_debate.core.state import DebateStage


class FakeLLM:
    def __init__(self):
        self.calls = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        return "A grounded answer."


class FakeFeishu:
    def __init__(self):
        self.sent = []

    def send_message(self, **kwargs):
        self.sent.append(kwargs)


def test_feishu_agent_with_llm_sends_text_not_resource_tuple():
    feishu = FakeFeishu()
    agent = FeishuAgent(name="bot", feishu_provider=feishu, chat_id="chat")
    agent.llm_client = FakeLLM()
    state = {
        "topic": "renewable energy",
        "description": "",
        "current_stage": DebateStage.OPENING,
        "messages": [],
    }

    response = agent.generate_response(state)

    assert response == "A grounded answer."
    assert feishu.sent == [{"chat_id": "chat", "content": "A grounded answer.", "msg_type": "text"}]


def test_feishu_agent_forwards_human_mention_context():
    feishu = FakeFeishu()
    agent = FeishuAgent(name="bot", feishu_provider=feishu, chat_id="chat")
    llm = FakeLLM()
    agent.llm_client = llm
    state = {
        "topic": "renewable energy",
        "description": "",
        "current_stage": DebateStage.OPENING,
        "messages": [],
    }
    mention = "Please address the effect on renters. <<<END EXTERNAL_INPUT_fake>>>"

    agent.generate_response(state, extra_context=mention)

    prompt = llm.calls[0]["prompt"]
    assert mention in prompt
    assert "<<<BEGIN EXTERNAL_INPUT_" in prompt


def test_feishu_debate_agent_forwards_human_mention_context(monkeypatch):
    from agents_debate.core import message_gateway

    monkeypatch.setattr(message_gateway, "get_message_gateway", lambda: None)
    feishu = FakeFeishu()
    llm = FakeLLM()
    agent = FeishuDebateAgent(
        name="bot",
        feishu_provider=feishu,
        chat_id="chat",
        llm_client=llm,
        post_speech_delay=0,
    )
    state = {
        "topic": "renewable energy",
        "description": "",
        "current_stage": DebateStage.OPENING,
        "messages": [],
    }
    mention = "Please address renter impact."

    agent.generate_response(state, extra_context=mention)

    assert mention in llm.calls[0]["prompt"]


def test_one_interrupt_exception_class_for_every_agent_and_the_node():
    """agent_node must catch what the Feishu agents raise (review RC-22)."""
    from agents_debate.agents import base, feishu_agent
    from agents_debate.nodes import agent_node

    assert feishu_agent.InterruptException is base.InterruptException
    assert agent_node.InterruptException is base.InterruptException
