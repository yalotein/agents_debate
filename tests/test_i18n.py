"""Debate language and reader language (design 40 sections 2 and 3; plan row 3.6).

The Wave 3 check: a debate created with language ``zh`` has no English system
line in its transcript. It runs the real compiled graph with scripted seats
that speak Chinese, so every line of the stored transcript must hold a Han
character and no line may hold two English words in a row.
"""

import contextlib
import io
import json
import os
import re
import subprocess
import sys

import pytest

from agents_debate import cli
from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import MessageGateway, reset_message_gateway
from agents_debate.core.state import create_initial_state
from agents_debate.i18n import pick_lang, resolve_debate_language, tr
from agents_debate.engine.speaker import create_agent_node
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.engine import DebateOrchestrator
from agents_debate.providers.base import AgentResult

HAN = re.compile(r"[㐀-鿿]")
ENGLISH_WORDS = re.compile(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}")


@pytest.mark.parametrize(
    ("topic", "expected"),
    [
        ("Should we move the API to Rust?", "en"),
        ("我们是否应该把 API 迁移到 Rust？", "zh"),
        ("LangGraph 和 CrewAI 哪个更适合我们", "zh"),
    ],
)
def test_a_left_out_language_is_settled_from_the_topic(topic, expected):
    assert resolve_debate_language(None, topic) == expected
    assert DebateConfig(topic=topic).language == expected


def test_an_explicit_language_wins_over_the_topic_and_auto_is_not_a_value():
    assert DebateConfig(topic="我们是否应该迁移？", language="en").language == "en"
    with pytest.raises(ValueError):
        DebateConfig(topic="t", language="auto")


def test_the_default_role_is_in_the_debate_language():
    config = DebateConfig(topic="t", language="zh", agents=[AgentConfig(name="A")])
    assert config.agents[0].role == "辩论参与者"
    assert DebateConfig(topic="t", agents=[AgentConfig(name="A")]).agents[0].role == (
        "Debate participant"
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("zh-CN", "zh"),
        ("zh_CN.UTF-8", "zh"),
        ("zh-Hant", "zh"),
        ("en-GB", "en"),
        ("en_US.UTF-8", "en"),
        ("fr-FR", "en"),
        ("C", "en"),
        ("", "en"),
    ],
)
def test_reader_language_codes(value, expected):
    assert pick_lang(None, value) == expected
    assert pick_lang("zh", value) == "zh"


def test_cli_reader_language_order(monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_LANG", "fr")
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")
    assert cli.reader_lang([]) == "zh"
    monkeypatch.setenv("AGENTS_DEBATE_LANG", "en")
    assert cli.reader_lang([]) == "en"
    assert cli.reader_lang(["topic", "--lang", "zh"]) == "zh"
    assert cli.reader_lang(["--lang=zh"]) == "zh"


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (["--help"], "智能体 CLI 与人之间的辩论"),
        (["debates", "create", "--help"], "辩论语言：en、zh 或 auto"),
        (["legacy", "--help"], "多智能体辩论平台"),
    ],
)
def test_cli_help_is_in_the_reader_language(words, expected):
    env = {**os.environ, "AGENTS_DEBATE_LANG": "zh"}
    result = subprocess.run(
        [sys.executable, "-m", "agents_debate", *words],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert result.returncode == 0
    assert expected in result.stdout


class CapturingProvider:
    """A provider that records the prompts it is given."""

    def __init__(self):
        self.calls = []

    def supports_web_research(self):
        return False

    def call_agent(self, instruction, system_prompt=None, work_dir=None):
        self.calls.append((instruction, system_prompt))
        return AgentResult(success=True, result="我支持。", trajectory=[], metadata={})

    def stop(self):
        pass


def test_a_zh_debater_prompt_holds_the_chinese_rule_line_and_stage_name():
    provider = CapturingProvider()
    agent = ProviderAgent(name="Pro", persona="advocate", provider=provider)
    agent.message_gateway = MessageGateway()
    state = create_initial_state("t", [{"name": "Pro"}], {"language": "zh"})
    state["current_round"] = 2
    state["current_stage"] = "rebuttal"

    agent.generate_response(state)

    [(instruction, system_prompt)] = provider.calls
    assert "Current stage: 反驳" in instruction
    assert tr("prompt.rule.language", "zh") in system_prompt
    assert "Write every speech in English." not in system_prompt


def test_an_en_debater_prompt_names_english():
    provider = CapturingProvider()
    agent = ProviderAgent(name="Pro", persona="advocate", provider=provider)
    agent.message_gateway = MessageGateway()
    agent.generate_response(create_initial_state("t", [{"name": "Pro"}], {"language": "en"}))
    assert "Write every speech in English." in provider.calls[0][1]


def test_a_zh_human_mention_reply_is_chinese():
    gateway = MessageGateway()
    state = create_initial_state("t", [{"name": "Human"}], {"language": "zh"})
    gateway.queue_message_for_agent("Human", {"content": "请看成本。", "sender_id": "观察者"})
    node = create_agent_node(HumanAgent(name="Human", persona="p"), message_gateway=gateway)
    assert node(state).update["messages"][-1]["content"] == "收到 观察者 的艾特：请看成本。"


class ChineseSeat:
    def __init__(self, name):
        self.name, self.stance, self.role, self.provider = name, "neutral", "参与者", None

    def generate_response(self, state, memory_context=None, extra_context=None):
        return f"第{state['current_round']}轮，我认为成本和风险都需要重新评估。", []


class InterruptedSeat(ChineseSeat):
    """While it speaks in round 1, a human types into the interrupt box (F4)."""

    gateway = None

    def generate_response(self, state, memory_context=None, extra_context=None):
        if state["current_round"] == 1:
            assert self.gateway.request_human_intervention(message="请回应成本问题")
        return super().generate_response(state, memory_context, extra_context)


class BrokenSeat(ChineseSeat):
    def generate_response(self, state, memory_context=None, extra_context=None):
        raise RuntimeError("provider down")


class ScriptedJudge:
    def __init__(self, output):
        self.output, self.calls = output, []

    def call_agent(self, instruction, system_prompt=None, work_dir=None):
        self.calls.append(instruction)
        return AgentResult(success=True, result=self.output, trajectory=[], metadata={})

    def cleanup(self):
        pass


def run_zh_debate(judge=None):
    reset_message_gateway()
    names = ["Pro", "Con", "Down"]
    config = DebateConfig(
        topic="Should the team adopt a four-day week?",  # English topic: the field decides
        language="zh",
        description="简报" * 1_100,  # long enough to be shortened in the opening notice
        agents=[AgentConfig(name=name) for name in names],
        termination=TerminationConfig(max_rounds=3),
    )
    seats = {"Pro": InterruptedSeat("Pro"), "Con": ChineseSeat("Con"), "Down": BrokenSeat("Down")}
    orchestrator = DebateOrchestrator(post_speech_delay=0)
    seats["Pro"].gateway = orchestrator.message_gateway
    with contextlib.redirect_stdout(io.StringIO()):
        orchestrator.setup(config, prebuilt_agents=seats)
        if judge is not None:
            orchestrator.judge_provider = judge
            orchestrator._build_workflow()
        result = orchestrator.run_debate()
    return result


def assert_no_english_system_line(messages):
    topic = "Should the team adopt a four-day week?"
    for message in messages:
        for line in message["content"].replace(topic, "").splitlines():
            if not line.strip():
                continue
            assert HAN.search(line), f"{message['agent_name']}: {line!r}"
            assert not ENGLISH_WORDS.search(line), f"{message['agent_name']}: {line!r}"


def test_a_zh_debate_with_no_synthesis_has_no_english_system_line(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    result = run_zh_debate()
    messages = result["state"]["messages"]
    kinds = {message["agent_name"] for message in messages}
    # opening, facts, circuit, failure, and the human's interrupt
    assert {"Moderator", "Judge", "System", "Down", "Human"} <= kinds
    assert messages[-1]["content"].startswith(tr("transcript.judge.no_synthesis", "zh"))
    assert result["status"] == "aborted"  # a failed speech still marks the run, in any language
    assert_no_english_system_line(messages)
    archive = json.loads(open(result["export_path"], encoding="utf-8").read())
    assert archive["config"]["language"] == "zh"


def test_a_zh_judge_verdict_has_chinese_labels_and_prompt_line(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    footer = {
        "recommendation": "先试点。",
        "confidence": 0.6,
        "blind_spots": [{"text": "成本未知。"}],
    }
    judge = ScriptedJudge(f"各方同意先做试点。\n\n```json\n{json.dumps(footer)}\n```")

    result = run_zh_debate(judge)

    assert result["synthesis"]["decided"] is True
    assert tr("prompt.rule.judge_language", "zh") in judge.calls[0]
    assert "建议：先试点。" in result["conclusion"]
    assert_no_english_system_line(result["state"]["messages"])
