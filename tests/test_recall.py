"""Recall at start without services (plan row 8.2; design 12 section 9.8, B22).

The choice of investigations and the labelled lines are pure functions of AM's answers, shaped
as ``list_investigations``, ``search_memory`` and ``recall_investigation`` give them; the live
round trip is ``tests/service/test_recall_live.py`` and the a2a body check is
``tests/a2a/test_a2a_recall_live.py`` (tier 2).
"""

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.state import create_initial_state
from agents_debate.errors import ApiError
from agents_debate.identity import Platform
from agents_debate.runner.seats import give_recall
from agents_debate.service.context import Ctx
from agents_debate.service.recall import (
    _recall, by_search, by_title, recall, shown, topic_tokens, trust,
)  # fmt: skip
from tests.test_memory_front_door import catalogue
from tests.test_provider_memory_block import ScriptedProvider

OWN = "11111111-1111-4111-8111-111111111111"


def row(id_: str, title: str, findings: int = 2, when: str = "2026-11-20T08:00:00+00:00"):
    return {"id": id_, "title": title, "finding_count": findings, "last_activity": when}


def test_topic_tokens_drop_short_latin_words_stop_words_and_question_pairs():
    assert topic_tokens("Should we adopt a 4-day week?") == {"adopt", "day", "week"}
    assert topic_tokens("公司是否应该实行四天工作制") == {
        "公司", "司是", "该实", "实行", "行四", "四天", "天工", "工作", "作制"
    }  # fmt: skip


def test_title_match_needs_two_tokens_skips_itself_and_empty_ones_and_takes_three():
    rows = [
        row(OWN, "公司实行四天工作制的效果"),  # the running debate itself
        row("a", "四天工作制：试点结果"),  # 四天, 工作, 作制
        row("b", "四天工作制", findings=0),  # nothing recorded
        row("c", "学校是否应该禁止手机"),  # only the question pairs, which never count
        row("d", "Should we adopt X?"),
        row("e", "工作制改革与四天周"),
        row("f", "四天工作制 again"),
        row("g", "四天工作制 third"),
    ]
    picked = by_title(rows, "公司是否应该实行四天工作制", OWN)
    assert [r["id"] for r in picked] == ["a", "e", "f"]
    english = [row("x", "Remote work and output"), row("y", "Should we adopt remote hiring?")]
    assert [r["id"] for r in by_title(english, "Does remote work raise output?", OWN)] == ["x"]


def test_semantic_search_replaces_the_title_match_only_when_it_is_not_degraded():
    rows = [row("a", "unrelated words"), row(OWN, "self"), row("z", "empty", findings=0)]
    hit = {"metadata": {"namespace": "investigation", "thread_id": "a"}}
    own = {"metadata": {"namespace": "investigation", "thread_id": OWN}}
    note = {"metadata": {"namespace": "notes", "thread_id": "a"}}
    assert by_search({"degraded": False, "results": [own, hit, hit]}, rows, OWN) == [rows[0]]
    assert by_search({"degraded": True, "results": [hit]}, rows, OWN) == []
    assert by_search({"degraded": False, "results": [note, own]}, rows, OWN) == []
    assert by_search({"results": [hit]}, rows, OWN) == []  # no degraded flag: not trusted


def test_lines_keep_speaker_and_stance_and_carry_a_trust_label():
    answer = {
        "decided": [
            "[A1 agreed] Lin (support): A four-day week cut sick leave.",
            "[verdict, judge seat] Run a second pilot.",
            "Ruled out: [B2] Omar (oppose): Output always falls. — conceded by Omar in round 3",
            "[A3 contested] Lin (support): Written decided by hand.",
            "A note another tool wrote.",
        ],
        "still_open": [
            "[A4 agreed] Lin (support): agreed but open. (no provenance recorded yet)",
            "[Q2 unanswered question] Omar: What about shifts? (no provenance recorded yet)",
            "[blind spot: unanswered_attack] Nobody answered B4. (no provenance recorded yet)",
        ],
        "what_matters_now": ["never shown"],
    }
    lines = shown(row("a", "Four-day  week\npilot"), answer, "en")
    assert lines[0] == (
        '[agreed earlier] "Four-day week pilot" (2026-11-20): '
        "[A1 agreed] Lin (support): A four-day week cut sick leave."
    )
    labels = [line.split("]", 1)[0] for line in lines]
    assert labels == ["[agreed earlier", "[agreed earlier", "[conceded earlier", "[not settled",
                      "[unlabelled", "[not settled", "[not settled", "[not settled"]  # fmt: skip
    assert not any("never shown" in line for line in lines)
    assert trust("[A1 agreed] Lin (support): x", "still_open") == "unsettled"
    assert shown(row("a", "t"), answer, "zh")[0].startswith("[早先已达成一致]")


def test_memory_that_does_not_answer_starts_the_debate_without_recall():
    ctx = Ctx(None, "en", "r", Platform("http://127.0.0.1:9"), "team_x", bearer="sk_am_throwaway")
    assert recall(ctx, OWN, "Does remote work raise output?", "en") == {
        "status": "failed", "reason": "MEMORY_UNAVAILABLE", "method": None,
        "investigations": [], "lines": [], "carried": [],
    }  # fmt: skip


def seat_agent(name: str) -> ProviderAgent:
    return ProviderAgent(name=name, persona="economist", provider=ScriptedProvider(["speech"]))


def opening(agent: ProviderAgent, stage: str = "opening") -> str:
    state = create_initial_state("Does remote work raise output?", [
        {"name": agent.name, "stance": "support", "role": "r", "description": "d"}], {})  # fmt: skip
    state["current_stage"] = stage
    agent.generate_response(state)
    return agent.provider.instructions[-1]


def test_recalled_lines_reach_the_opening_inside_the_fence_and_a2a_seats_only_when_shared():
    marker = '[agreed earlier] "Remote work" (2026-11-20): [A1 agreed] Lin (support): ZZ-RECALLED'
    seats = [{"name": "Cy", "kind": "claude_code"}, {"name": "Rex", "kind": "a2a"}]
    engine = SimpleNamespace(agents={s["name"]: seat_agent(s["name"]) for s in seats})
    give_recall(engine, seats, {"lines": [marker], "shared_with_remote": False})
    local = opening(engine.agents["Cy"])
    begin, end = local.index("<<<BEGIN", local.index("Unverified claims")), local.index(marker)
    assert begin < end < local.index("<<<END", end)
    assert "ZZ-RECALLED" not in opening(engine.agents["Rex"])
    assert "ZZ-RECALLED" not in opening(engine.agents["Cy"], "rebuttal")  # the opening only

    engine = SimpleNamespace(agents={s["name"]: seat_agent(s["name"]) for s in seats})
    give_recall(engine, seats, {"lines": [marker], "shared_with_remote": True})
    assert "ZZ-RECALLED" in opening(engine.agents["Rex"])


def test_a_recall_past_its_deadline_makes_no_further_call():
    """W8-08: a recall the start stopped waiting for must not keep using the host's AM budget."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.setblocking(False)
        url = "http://127.0.0.1:%d" % listener.getsockname()[1]
        ctx = Ctx(None, "en", "r", Platform(url), "team_x", bearer="sk_am_throwaway")
        with pytest.raises(ApiError) as late:
            _recall(ctx, OWN, "Does remote work raise output?", "en", None, time.monotonic())
        assert late.value.code == "MEMORY_UNAVAILABLE"
        with pytest.raises(BlockingIOError):  # nobody connected
            listener.accept()


def test_recall_asks_memory_for_no_model_narrative():
    """Three model-worded recalls could outrun the 5 s, so each asks for ``narrative`` false."""
    sent: list[tuple[str, dict]] = []
    answers = {
        "list_investigations": {"investigations": [row("inv1", "Remote work output study")]},
        "search_memory": {"degraded": True},
        "recall_investigation": {"decided": ["[A1 agreed] Lin (support): Output held."]},
    }

    class AM(BaseHTTPRequestHandler):  # a real socket answering as AM's front door
        def log_message(self, *args):
            pass

        def answer(self, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.answer(catalogue())

        def do_POST(self):
            tool = self.path.rsplit("/", 1)[1]
            sent.append((tool, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.answer(answers[tool])

    server = ThreadingHTTPServer(("127.0.0.1", 0), AM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = "http://127.0.0.1:%d" % server.server_address[1]
        ctx = Ctx(None, "en", "r", Platform(url), "team_x", bearer="sk_am_throwaway")
        got = _recall(ctx, OWN, "Does remote work raise output?", "en", None, time.monotonic() + 5)
    finally:
        server.shutdown()
    assert got["investigations"] == [{"id": "inv1", "title": "Remote work output study"}]
    assert [body for tool, body in sent if tool == "recall_investigation"] == [
        {"investigation_id": "inv1", "budget_chars": 4000, "narrative": False,
         "workspace_id": "team_x"}
    ]  # fmt: skip
