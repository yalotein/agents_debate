"""Evidence states (design 11 section 6, row 7.4): cited, reachable, grounded, contradicted.

A local http.server stands in for the web; no test here touches the internet. A state the hub
did not measure must read null ("not checked"), never false.
"""

import json
import threading
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.engine.accept import ledgered, speech_message
from agents_debate.protocol.evidence import check, contradicted
from agents_debate.protocol.ledger import apply_footer, view
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.providers.offered import OfferedProvider
from agents_debate.providers.research_status import normalize_search_activity
from agents_debate.utils.citation_check import CitationChecker
from tests.citations.support import _ProbeHandler


@pytest.fixture
def web():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ProbeHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def footer(sources, claims=(), replies=()):
    return {"position": "p", "claims": list(claims), "replies": list(replies),
            "sources": [{"url": u, "title": f"t{n}"} for n, u in enumerate(sources, 1)]}  # fmt: skip


def searched(*urls):
    """The turn's search activity from a scripted stream, as the Claude CLI 2.1.330 sends it."""
    links = json.dumps([{"title": u, "url": u} for u in urls])
    trajectory = [
        {"type": "system", "subtype": "init", "tools": ["WebSearch"]},
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "WebSearch", "input": {"query": "q"}}]}},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t1",
             "content": f"Web search results for query: \"q\"\n\nLinks: {links}"}]}},
        {"type": "result", "subtype": "success", "result": "done"},
    ]  # fmt: skip
    return normalize_search_activity(trajectory, enabled=True)


def test_reachable_is_true_false_or_not_checked(web):
    urls = [f"{web}/ok", f"{web}/missing", f"{web}/a", f"{web}/b", f"{web}/c", f"{web}/uncited"]
    cites = [{"text": "x", "sources": [1, 2, 3, 4]}, {"text": "y", "sources": [5]}]
    rows, _ = check(
        footer(urls, claims=cites), [], CitationChecker(allow_private_networks=True), None
    )
    assert [r["cited"] for r in rows] == [True] * 5 + [False]
    # 200, 404, two more 200s, then the speech's budget of 4 is spent; an uncited source is
    # never probed.
    assert [r["reachable"] for r in rows] == [True, False, True, True, None, None]
    assert [r["url"] for r in rows] == urls and rows[0]["title"] == "t1"


def test_reply_sources_are_cited_and_checks_off_leave_not_checked(web):
    body = footer([f"{web}/ok"], replies=[{"claim": "A1", "move": "rebut", "text": "r",
                                           "sources": [1]}])  # fmt: skip
    rows, _ = check(body, [], None, None)
    assert (rows[0]["cited"], rows[0]["reachable"]) == (True, None)


def test_footer_sources_go_first_and_share_the_budget_with_prose_links(web):
    prose = [{"type": "url", "title": u, "url": u, "verified": False, "format_valid": True}
             for u in (f"{web}/ok", f"{web}/p1", f"{web}/p2", f"{web}/p3")]  # fmt: skip
    checker = CitationChecker(allow_private_networks=True)
    body = footer(
        [f"{web}/f1", f"{web}/f2", f"{web}/f3"], claims=[{"text": "x", "sources": [1, 2, 3]}]
    )
    rows, resources = check(body, prose, checker, None)
    assert [r["reachable"] for r in rows] == [True, True, True]
    assert [r["verified"] for r in resources] == [True, None, None, None]
    assert checker.requests_sent == 4


def test_a_checker_failure_leaves_the_speech_and_not_checked():
    class Broken:
        def check_resources(self, items):
            raise RuntimeError("checker bug")

    prose = [{"url": "https://example.com/x", "verified": False}]
    rows, resources = check(footer(["https://example.com/x"], claims=[{"text": "x", "sources": [1]}]),
                            prose, Broken(), None)  # fmt: skip
    assert rows[0]["reachable"] is None and resources == prose


def test_grounded_comes_from_the_seats_own_search_results():
    found, other = "https://docs.python.org/3/whatsnew/3.13.html", "https://example.org/made-up"
    body = footer([found + "/", other], claims=[{"text": "x", "sources": [1, 2]}])
    rows, _ = check(body, [], None, searched(found))
    assert [r["grounded"] for r in rows] == [True, False]
    # The seat had search off, or never searched: nothing it cites can be grounded.
    off = normalize_search_activity([], enabled=False)
    assert [r["grounded"] for r in check(body, [], None, off)[0]] == [False, False]
    # A search ran but its results were not in the stream: not checked.
    blind = {"enabled": True, "status": "unknown", "calls": 1, "sources": []}
    assert [r["grounded"] for r in check(body, [], None, blind)[0]] == [None, None]
    # A remote seat: the hub cannot see its tools.
    assert [r["grounded"] for r in check(body, [], None, None)[0]] == [None, None]


def test_the_engine_measures_grounded_only_where_it_sees_the_tools():
    url = "https://docs.python.org/3/"
    text = "Prose.\n\n```json\n" + json.dumps(footer([url], claims=[{"text": "c", "sources": [1]}])) + "\n```"  # fmt: skip
    state = create_initial_state("t", [{"name": "Ada"}, {"name": "Bo"}], {})
    state["current_round"], state["current_stage"] = 1, DebateStage.OPENING
    local = SimpleNamespace(name="Ada", provider=ClaudeCodeProvider(),
                            last_research_status=searched(url), last_obligations=[])  # fmt: skip
    remote = SimpleNamespace(name="Ada", provider=OfferedProvider("connected"),
                             last_research_status=searched(url), last_obligations=[])  # fmt: skip
    seen = speech_message(local, text, state, [])
    assert seen["metadata"]["evidence"] == [
        {"url": url, "title": "t1", "cited": True, "reachable": None, "grounded": True}]  # fmt: skip
    assert speech_message(remote, text, state, [])["metadata"]["evidence"][0]["grounded"] is None
    # The claim in the ledger carries its sources with the measured states.
    (added,) = [e for e in ledgered(local, seen, state, []) if e["type"] == "claim.added"]
    assert added["evidence"] == seen["metadata"]["evidence"]


def claim_with(rebut):
    """A1 by seat A cites S1; seat B answers with ``rebut`` (or nothing)."""
    log, _ = apply_footer([], "A", 1, "opening", footer(["https://a.example/1"],
                          claims=[{"text": "c", "sources": [1]}]), [], "AB")  # fmt: skip
    for move, sources in rebut:
        body = footer(["https://b.example/1"] if sources else [],
                      replies=[{"claim": "A1", "move": move, "text": "r",
                                "sources": [1] if sources else []}])  # fmt: skip
        new, dropped = apply_footer(log, "B", 2, "rebuttal", body, [], "AB")
        assert dropped == 0
        log += new
    a1 = view(log)["claims"]["A1"]
    return contradicted(a1["seat"], [(r["seat"], r["move"], r["withdrawn_round"], r["evidence"])
                                     for r in a1["replies"]])  # fmt: skip


def test_contradicted_needs_a_standing_rebut_with_a_source_of_its_own():
    assert claim_with([]) is False
    assert claim_with([("rebut", False)]) is False  # a rebut with no source
    assert claim_with([("rebut", True)]) is True
    assert claim_with([("rebut", True), ("concede", False)]) is False  # B withdrew it
    assert contradicted("A", [("A", "rebut", None, [{"url": "u"}])]) is False  # its own seat


def test_a_host_that_does_not_resolve_or_is_refused_is_not_checked_not_unreachable(web):
    """F51: unreachable is an allowed address that failed; the egress rules and DNS ask nothing."""
    urls = ["https://no-such-host.invalid/x", f"{web}/ok", "http://10.0.0.1/x"]
    body = footer(urls, claims=[{"text": "x", "sources": [1, 2, 3]}])
    rows, _ = check(body, [], CitationChecker(), None)  # the loopback server is refused too
    assert [r["reachable"] for r in rows] == [None, None, None]
    allowed = CitationChecker(allow_private_networks=True)
    missing = footer([f"{web}/missing"], claims=[{"text": "x", "sources": [1]}])
    assert check(missing, [], allowed, None)[0][0]["reachable"] is False
