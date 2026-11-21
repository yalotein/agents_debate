from agents_debate.agents.feishu_agent import FeishuAgent
from agents_debate.core.state import DebateStage


class FakeFeishu:
    def __init__(self):
        self.sent = []

    def send_message(self, **kwargs):
        self.sent.append(kwargs)


def test_feishu_agent_sends_text_not_resource_tuple():
    feishu = FakeFeishu()
    agent = FeishuAgent(name="bot", feishu_provider=feishu, chat_id="chat")
    state = {
        "topic": "renewable energy",
        "description": "",
        "current_stage": DebateStage.OPENING,
        "messages": [],
    }

    response = agent.generate_response(state)

    assert isinstance(response, str) and "renewable energy" in response
    assert feishu.sent == [{"chat_id": "chat", "content": response, "msg_type": "text"}]


def test_one_interrupt_exception_class_for_every_agent_and_the_node():
    """agent_node must catch what the agents raise (review RC-22)."""
    from agents_debate.agents import base
    from agents_debate.engine import speaker as agent_node

    assert agent_node.InterruptException is base.InterruptException
