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
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.state import create_initial_state
from agents_debate.errors import ApiError
from agents_debate.i18n import tr
from agents_debate.identity import Platform
from agents_debate.runner.seats import give_recall
from agents_debate.service import recall as service
from agents_debate.service.context import Ctx
from agents_debate.service.recall import (
    BUDGET_CHARS, LINE_CHARS, _recall, by_search, by_title, recall, shown, topic_tokens, trust,
)  # fmt: skip
from agents_debate.utils.prompt_boundary import GAP_CODES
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


def test_semantic_search_replaces_the_title_match_only_when_the_index_answered_in_full():
    """R3 lenses:AMMEM-3: AM's guard never sends ``degraded``. It turns a degraded search (no
    index, RAGFlow down, the workspace's dataset not ready) into a ``warnings`` entry, and a
    healthy answer is ``results`` and ``workspace_id``. The rule read ``degraded is False``, so
    no real search was ever trusted and the method was always ``title``."""
    rows = [row("a", "unrelated words"), row(OWN, "self"), row("z", "empty", findings=0)]
    hit = {"metadata": {"namespace": "investigation", "thread_id": "a"}}
    own = {"metadata": {"namespace": "investigation", "thread_id": OWN}}
    note = {"metadata": {"namespace": "notes", "thread_id": "a"}}
    healthy = {"results": [own, hit, hit], "workspace_id": "team_x"}
    assert by_search(healthy, rows, OWN) == [rows[0]]  # AM's real answer, as its guard shapes it
    assert by_search({"degraded": False, "results": [own, hit, hit]}, rows, OWN) == [rows[0]]
    assert by_search({**healthy, "warnings": []}, rows, OWN) == [rows[0]]  # no warning: trusted
    for code in (
        "RAGFLOW_UNCONFIGURED",
        "RAGFLOW_UNAVAILABLE",
        "DATASET_UNAVAILABLE",
        "WORKSPACE_PREPARING",
    ):
        warned = {
            "code": code,
            "message": "The index is not available.",
            "message_zh": "索引不可用。",
            "details": {},
        }
        assert by_search({**healthy, "warnings": [warned]}, rows, OWN) == [], code  # fmt: skip
    assert by_search({"degraded": True, "results": [hit]}, rows, OWN) == []  # an AM that says so
    assert by_search({"degraded": False, "results": [note, own]}, rows, OWN) == []
    for not_an_answer in ([hit], {"hits": [hit]}, {"results": hit}, {"results": None}, None):
        assert by_search(not_an_answer, rows, OWN) == []


def test_lines_keep_speaker_and_stance_and_carry_a_trust_label():
    answer = {
        "decided": [
            "[A1 agreed] Lin (support): A four-day week cut sick leave.",
            "[verdict, judge seat] Run a second pilot.",
            "Ruled out: [B2] Omar (oppose): Output always falls. — conceded by Omar in round 3",
            "[A3 contested] Lin (support): Written decided by hand.",
            "A note another tool wrote.",
        ],
        # A still-open line is its summary alone (I-048 a): its note is the gap code in `items`.
        "still_open": [
            "[A4 agreed] Lin (support): agreed but open.",
            "[Q2 unanswered question] Omar: What about shifts?",
            "[blind spot: unanswered_attack] Nobody answered B4.",
        ],
        "what_matters_now": ["never shown"],
    }
    lines = [line for line, _ in shown(row("a", "Four-day  week\npilot"), answer, "en")]
    assert lines[0] == (
        '[agreed earlier] "Four-day week pilot" (2026-11-20): '
        "[A1 agreed] Lin (support): A four-day week cut sick leave."
    )
    assert lines[6].endswith("[Q2 unanswered question] Omar: What about shifts?")  # bare: no note
    labels = [line.split("]", 1)[0] for line in lines]
    assert labels == ["[agreed earlier", "[agreed earlier", "[conceded earlier", "[not settled",
                      "[unlabelled", "[not settled", "[not settled", "[not settled"]  # fmt: skip
    assert not any("never shown" in line for line in lines)
    assert trust("[A1 agreed] Lin (support): x", "still_open") == "unsettled"
    assert shown(row("a", "t"), answer, "zh")[0][0].startswith("[早先已达成一致]")


Q2 = "[Q2 unanswered question] Omar: What about shifts?"
A4 = "[A4 agreed] Lin (support): agreed but open."


def test_a_still_open_line_carries_its_gap_as_a_code_beside_it_never_as_english_on_the_line():
    """I-048 a (I18N-10): agents_memory sends a still-open line as its summary alone and why it is
    open as the ``gap`` code of its item. The code is found by the line's text: AM packs items and
    lines under one budget and may keep an item whose line it dropped, so places do not line up."""
    agreed = "[A1 agreed] Lin (support): A four-day week cut sick leave."
    answer = {
        "decided": [agreed],
        "still_open": [Q2, A4],
        # Another order than the lines, an item with no line of its own, and a code AD does not know.
        "items": {
            "still_open": [
                {"summary": A4, "gap": "weak_evidence"},
                {"summary": "Dropped from the lines", "gap": "no_provenance"},
                {"summary": Q2, "gap": "no_provenance"},
                {"summary": "A code of a newer AM", "gap": "source_lost"},
            ]
        },
    }
    answer["still_open"].append("A code of a newer AM")  # no label either: another tool's line
    assert shown(row("a", "t"), answer, "en") == [
        (f'[agreed earlier] "t" (2026-11-20): {agreed}', None),
        (f'[not settled] "t" (2026-11-20): {Q2}', "no_provenance"),
        (f'[not settled] "t" (2026-11-20): {A4}', "weak_evidence"),
        ('[unlabelled] "t" (2026-11-20): A code of a newer AM', None),
    ]  # fmt: skip
    bare = {key: value for key, value in answer.items() if key != "items"}
    assert [code for _, code in shown(row("a", "t"), bare, "en")] == [None] * 4  # an older AM
    assert set(GAP_CODES) == {"no_provenance", "weak_evidence"}


def test_a_still_open_line_is_found_by_its_collapsed_text_however_its_item_is_spaced():
    """K:CONTRACT-3: agents_memory checks a summary only for being non-empty and sends the same
    raw string as the line and as its item's summary. The line shown is whitespace-collapsed, so
    the code is looked up by the collapsed text: a double space, a tab, a line break or a
    non-breaking space in the summary loses it no more."""
    raw = "[A5 open] Lin (support): Two  spaces,\ta tab,\na break\u00a0and a non-breaking one."
    answer = {"decided": [], "still_open": [raw],
              "items": {"still_open": [{"summary": raw, "gap": "weak_evidence"}]}}  # fmt: skip
    ((line, code),) = shown(row("a", "t"), answer, "en")
    assert code == "weak_evidence"
    assert line.endswith(
        "[A5 open] Lin (support): Two spaces, a tab, a break and a non-breaking one."
    )


def test_the_lines_are_kept_within_the_design_budget_and_no_placeholder_sentence_is_one():
    """K:SVC-1, K:CONTRACT-1: agents_memory packs the coded items first and the two lists last
    under one budget, so recall at start asks for a budget that holds the whole investigation and
    keeps the lines itself. The still-open lines go first (AM's own order between the two), each
    with its code, then the decided lines, while they fit the design's 4,000 characters (design
    12 section 9.8); a line that does not fit is dropped whole and a shorter one after it is kept.
    K:CONTRACT-4: an empty axis comes back as AM's English placeholder sentence. It is no
    finding and is not shown, so an investigation with nothing decided and nothing open, or with
    one axis empty, recalls no line of it."""

    def line(prefix: str, last: str) -> str:
        return prefix + "y" * (200 - len(prefix) - 1) + last  # 200 characters

    open_ = [line(f"[Q{n} unanswered question] Omar: ", "?") for n in range(1, 11)]
    agreed = [line(f"[A{n} agreed] Lin (support): ", ".") for n in range(1, 13)]
    short = "[verdict, judge seat] Run a pilot."
    answer = {
        "decided": agreed + [short], "still_open": open_,
        "items": {"still_open": [{"summary": text, "gap": "no_provenance"} for text in open_]},
    }  # fmt: skip
    assert {len(text) for text in agreed + open_} == {200}
    found = shown(row("a", "t"), answer, "en")
    kept = [line.split("): ", 1)[1] for line, _ in found]
    assert kept == agreed[:9] + [short] + open_  # decided first on the screen, as before
    assert [code for _, code in found if code] == ["no_provenance"] * 10
    spent = sum(len(text) + 4 for text in kept)  # as AM counts a line: its text and four more
    assert spent <= LINE_CHARS < spent + 204  # the first decided line it dropped would not fit
    empty = {"decided": ["Nothing settled yet."], "still_open": [
        "No evidence gaps \u2014 every open finding has supporting provenance."]}  # fmt: skip
    assert shown(row("a", "t"), empty, "en") == []
    assert shown(
        row("a", "t"), {"decided": ["Nothing settled yet."], "still_open": [Q2]}, "en"
    ) == [(f'[not settled] "t" (2026-11-20): {Q2}', None)]


def test_memory_that_does_not_answer_starts_the_debate_without_recall():
    ctx = Ctx(None, "en", "r", Platform("http://127.0.0.1:9"), "team_x", bearer="sk_am_throwaway")
    assert recall(ctx, OWN, "Does remote work raise output?", "en") == {
        "status": "failed", "reason": "MEMORY_UNAVAILABLE", "method": None,
        "investigations": [], "lines": [], "gaps": [], "carried": [],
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


def test_the_prompt_ends_a_gapped_line_with_its_codes_sentence_in_the_debates_language():
    """I-048 a, I18N-10 (design 40): a debater reads why a line is still open as the sentence of
    its code from ``prompt.recall.gap_*``, in the debate's language, as the block's header and
    labels are; the event's line itself stays bare (a screen words the code). The rest of the
    prompt frame is English whatever the language, so only that sentence changes."""
    settled = '[agreed earlier] "Remote work" (2026-11-20): [A1 agreed] Lin (support): ZZ-SETTLED'
    open_ = '[not settled] "Remote work" (2026-11-20): [Q2 unanswered question] Omar: ZZ-OPEN'
    seats = [{"name": "Cy", "kind": "claude_code"}]

    def said(payload: dict, lang: str = "en") -> str:
        engine = SimpleNamespace(agents={"Cy": seat_agent("Cy")})
        give_recall(engine, seats, payload, lang)
        return opening(engine.agents["Cy"])

    worded = said({"lines": [settled, open_], "gaps": [None, "weak_evidence"]})
    assert f"{open_} (only uncertain/contradicting evidence)\n" in worded
    assert f"{settled}\n" in worded  # a line with no gap ends as it is
    assert "no provenance" not in worded
    assert f"{open_} (no provenance recorded yet)\n" in said(
        {"lines": [open_], "gaps": ["no_provenance"]}
    )  # fmt: skip
    notes = {
        "en": ("(no provenance recorded yet)", "(only uncertain/contradicting evidence)"),
        "zh": ("（尚未记录来源）", "（仅有不确定或相反的来源）"),
    }
    for lang, (no_source_note, weak_note) in notes.items():
        no_source = said({"lines": [open_, settled], "gaps": ["no_provenance", None]}, lang)
        weak = said({"lines": [open_], "gaps": ["weak_evidence"]}, lang)
        assert f"{open_} {no_source_note}\n" in no_source and f"{settled}\n" in no_source, lang
        assert f"{open_} {weak_note}\n" in weak, lang
        # No sentence of the other language is on a line.
        other = [text for pair in notes.values() if pair != notes[lang] for text in pair]
        assert not [text for text in other if text in no_source or text in weak], lang
    # A code with no sentence of its own would reach a debater as its key.
    assert {code: (tr(f"prompt.recall.gap_{code}", "en"), tr(f"prompt.recall.gap_{code}", "zh"))
            for code in GAP_CODES} == {
        "no_provenance": (notes["en"][0], notes["zh"][0]),
        "weak_evidence": (notes["en"][1], notes["zh"][1]),
    }  # fmt: skip
    # An event stored before the codes existed, a code of another agents_memory, a list of codes
    # shorter than its lines: the line is given as it is.
    for payload in (
        {"lines": [open_]},
        {"lines": [open_], "gaps": ["another_code"]},
        {"lines": [settled, open_], "gaps": [None]},
    ):
        assert f"{open_}\n" in said(payload), payload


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


def test_recall_asks_memory_for_no_model_narrative_and_a_budget_that_loses_no_line():
    """Three model-worded recalls could outrun the 5 s, so each asks for ``narrative`` false. It
    asks for ``with_items``: a still-open line's note is the ``gap`` code of its item (I-048 a).
    K:SVC-1: AM packs the coded items first and the lines last under the one ``budget_chars``, so
    a budget that cannot hold the whole investigation drops the lines first: under the 8,000 the
    wave asked, a published debate of 16 or more items gave its follow-up few lines or none. The
    budget asked now holds any investigation AM fetches (the Workbench asks the same), and the
    lines are kept to the design's 4,000 here (``LINE_CHARS``; design 12 section 9.8)."""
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
    assert got["gaps"] == [None]
    assert BUDGET_CHARS == 1_000_000  # the design's call holds every investigation AM fetches
    assert LINE_CHARS == 4000  # and the lines kept are the design's 4,000 an investigation
    assert [body for tool, body in sent if tool == "recall_investigation"] == [
        {"investigation_id": "inv1", "budget_chars": BUDGET_CHARS, "narrative": False,
         "with_items": True, "workspace_id": "team_x"}
    ]  # fmt: skip


@contextmanager
def memory_platform(answers: dict, slow: str | None = None, seconds: float = 0.0):
    """AM's front door on a real local socket: ``GET /tools`` the catalogue, ``POST /tools/NAME``
    ``answers[NAME]``, after ``seconds`` when ``NAME`` is ``slow``. Yields its address and what
    each call sent."""
    sent: list[tuple[str, dict]] = []

    class AM(BaseHTTPRequestHandler):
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
            if tool == slow:
                time.sleep(seconds)
            self.answer(answers[tool])

    server = ThreadingHTTPServer(("127.0.0.1", 0), AM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield "http://127.0.0.1:%d" % server.server_address[1], sent
    finally:
        server.shutdown()
        server.server_close()


def recall_from(url: str, topic: str) -> dict:
    ctx = Ctx(None, "en", "r", Platform(url), "team_x", bearer="sk_am_throwaway")
    return _recall(ctx, OWN, topic, "en", None, time.monotonic() + 5)


#: What a search in full points at: an investigation whose title alone would never match.
FOUND = {"results": [{"content": "Handoffs cost.", "score": 0.9,
                      "metadata": {"namespace": "investigation", "thread_id": "inv2"}}],
         "workspace_id": "team_x"}  # fmt: skip
LISTED = {"investigations": [row("inv1", "Remote work output study"),
                             row("inv2", "Shift handoffs and their cost")]}  # fmt: skip
LINES = {"decided": ["[A1 agreed] Lin (support): Output held."]}
TOPIC = "Does remote work raise output?"


def test_a_search_the_index_answered_in_full_replaces_the_title_match():
    """R3 lenses:AMMEM-3, through AM's front door: the answer carries no ``degraded`` flag and
    no warning, so the investigation it points at is recalled and the method says ``semantic``."""
    with memory_platform({"list_investigations": LISTED, "search_memory": FOUND,
                          "recall_investigation": LINES}) as (_url, sent):  # fmt: skip
        got = recall_from(_url, TOPIC)

    assert got["method"] == "semantic"
    assert [found["id"] for found in got["investigations"]] == ["inv2"]  # the title takes inv1
    assert got["lines"] and [tool for tool, _body in sent].count("search_memory") == 1


def test_a_search_that_comes_back_with_a_warning_leaves_the_title_match_in_place():
    """AM says a degraded search with a warning (here: no index configured), never with a flag."""
    warned = {**FOUND, "results": [], "warnings": [
        {"code": "RAGFLOW_UNCONFIGURED", "message": "No index.", "message_zh": "没有索引。",
         "details": {}}]}  # fmt: skip
    with memory_platform({"list_investigations": LISTED, "search_memory": warned,
                          "recall_investigation": LINES}) as (_url, _sent):  # fmt: skip
        got = recall_from(_url, TOPIC)

    assert got["method"] == "title"
    assert [found["id"] for found in got["investigations"]] == ["inv1"]


def test_a_search_slower_than_its_bound_is_dropped_and_the_title_lines_still_come(monkeypatch):
    """R3 lenses:AMMEM-4: the index can hold AM for half a minute. Recall awaited the search
    inside its 5 s before any title line, so a slow index cost the lines and the event said
    ``MEMORY_UNAVAILABLE``. The search now has a bound of its own: past it the answer is not
    read, and the title match stands."""
    monkeypatch.setattr(service, "SEARCH_SECONDS", 0.05)
    with memory_platform(
        {"list_investigations": LISTED, "search_memory": FOUND, "recall_investigation": LINES},
        slow="search_memory", seconds=1.5,
    ) as (url, sent):  # fmt: skip
        began = time.monotonic()
        got = recall_from(url, TOPIC)
        took = time.monotonic() - began

    assert took < 1.0  # it did not wait for the index
    assert got["method"] == "title"
    assert [found["id"] for found in got["investigations"]] == ["inv1"]
    assert got["lines"] == [
        '[agreed earlier] "Remote work output study" (2026-11-20): [A1 agreed] Lin (support): Output held.'
    ]
    assert [tool for tool, _body in sent].count(
        "search_memory"
    ) == 1  # asked once; its answer unread
