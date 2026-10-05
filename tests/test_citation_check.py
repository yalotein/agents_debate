"""Citation existence checks (plan M5.2).

`verified` on a Resource means an HTTP fetch actually confirmed the cited
thing exists; `format_valid` only means the shape looked right. These tests
pin the bounded fetch layer and its wiring where speeches land. A local
threaded http.server stands in for the web — no test touches the internet.
"""

import importlib.util
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

requests = pytest.importorskip("requests", reason="citation checks need requests")

from agents_debate.core.state import create_initial_state  # noqa: E402
from agents_debate.nodes.agent_node import create_agent_node  # noqa: E402
from agents_debate.utils import citation_check  # noqa: E402
from agents_debate.utils.citation_check import (  # noqa: E402
    CitationChecker,
    check_url_for_resource,
    citation_checking_enabled,
)

SEEN_REQUESTS = []


class _ProbeHandler(BaseHTTPRequestHandler):
    """/ok -> 200; /no-head -> HEAD 405 (forces the ranged GET); /missing -> 404."""

    def do_HEAD(self):
        SEEN_REQUESTS.append((self.command, self.path, self.headers.get("Range")))
        if self.path == "/no-head":
            self.send_error(405)
        elif self.path == "/missing":
            self.send_error(404)
        else:
            self.send_response(200)
            self.send_header("Content-Length", "1")
            self.end_headers()

    def do_GET(self):
        SEEN_REQUESTS.append((self.command, self.path, self.headers.get("Range")))
        if self.path == "/missing":
            self.send_error(404)
        else:
            self.send_response(206)
            self.send_header("Content-Range", "bytes 0-0/10")
            self.send_header("Content-Length", "1")
            self.end_headers()
            self.wfile.write(b"x")

    def log_message(self, *args):
        pass


@pytest.fixture
def local_url():
    SEEN_REQUESTS.clear()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ProbeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def resource(url, **overrides):
    base = {"type": "url", "title": url, "url": url, "verified": False, "format_valid": True}
    base.update(overrides)
    return base


# --- live probes against the local server ---


def test_head_200_marks_verified(local_url):
    checked = CitationChecker().check_resources([resource(f"{local_url}/ok")])
    assert checked[0]["verified"] is True


def test_404_stays_unverified(local_url):
    checked = CitationChecker().check_resources([resource(f"{local_url}/missing")])
    assert checked[0]["verified"] is False


def test_head_rejected_falls_back_to_ranged_get(local_url):
    checked = CitationChecker().check_resources([resource(f"{local_url}/no-head")])
    assert checked[0]["verified"] is True
    gets = [s for s in SEEN_REQUESTS if s[0] == "GET" and s[1] == "/no-head"]
    assert gets, "a 405 HEAD must fall back to a GET"
    assert gets[0][2] == "bytes=0-0", "the fallback GET must be ranged to one byte"


def test_unreachable_port_fails_false_and_fast():
    # Grab a port nothing listens on, then bound the failure by timeout:
    # refused or timed out, the check must return quickly, never hang.
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    dead_port = sock.getsockname()[1]
    sock.close()

    started = time.monotonic()
    checked = CitationChecker(timeout=(0.3, 0.3)).check_resources(
        [resource(f"http://127.0.0.1:{dead_port}/x")]
    )
    elapsed = time.monotonic() - started
    assert checked[0]["verified"] is False
    assert elapsed < 10, "the failure path must be bounded, never hang the debate"


# --- offline unit probes with a fake session ---


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code

    def close(self):
        pass


class FakeSession:
    def __init__(self, statuses=()):
        self.statuses = list(statuses)
        self.head_calls = []
        self.get_calls = []

    def head(self, url, **kwargs):
        self.head_calls.append((url, kwargs))
        return FakeResponse(self.statuses.pop(0))

    def get(self, url, **kwargs):
        self.get_calls.append((url, kwargs))
        return FakeResponse(self.statuses.pop(0))


class ExplodingSession:
    def head(self, url, **kwargs):
        raise requests.exceptions.ConnectTimeout("socket unreachable")

    def get(self, url, **kwargs):
        raise requests.exceptions.ConnectTimeout("socket unreachable")


def test_network_exception_is_caught_not_raised():
    checked = CitationChecker(session=ExplodingSession()).check_resources(
        [resource("https://example.com/paper")]
    )
    assert checked[0]["verified"] is False


def test_per_debate_cap_bounds_the_request_count():
    session = FakeSession(statuses=[200, 200])
    checker = CitationChecker(max_checks=2, session=session)
    checked = checker.check_resources([resource(f"https://example.com/{i}") for i in range(4)])
    assert len(session.head_calls) == 2, "only the first max_checks resources may spend a request"
    assert [r["verified"] for r in checked] == [True, True, False, False]


def test_cache_hit_does_not_spend_the_cap():
    session = FakeSession(statuses=[200])
    checker = CitationChecker(max_checks=1, session=session)
    checked = checker.check_resources(
        [resource("https://example.com/same"), resource("https://example.com/same")]
    )
    assert len(session.head_calls) == 1
    assert [r["verified"] for r in checked] == [True, True]


class SlowOverlappingSession:
    """Records how many head() calls are in flight at once."""

    def __init__(self, delay=0.15):
        self.delay = delay
        self._lock = threading.Lock()
        self.in_flight = 0
        self.max_in_flight = 0

    def head(self, url, **kwargs):
        with self._lock:
            self.in_flight += 1
            self.max_in_flight = max(self.max_in_flight, self.in_flight)
        time.sleep(self.delay)
        with self._lock:
            self.in_flight -= 1
        return FakeResponse(200)

    def get(self, url, **kwargs):
        return FakeResponse(200)


def test_probes_overlap_instead_of_serializing():
    # "Bounded async" from plan M5.2 means one probe latency per speech, not
    # the sum: a multi-citation speech must probe concurrently.
    session = SlowOverlappingSession()
    checked = CitationChecker(session=session).check_resources(
        [resource(f"https://example.com/{i}") for i in range(3)]
    )
    assert [r["verified"] for r in checked] == [True, True, True]
    assert session.max_in_flight > 1, "existence probes must overlap, not run one-by-one"


# --- URL building ---


def test_doi_resource_checks_the_doi_org_url():
    session = FakeSession(statuses=[200])
    CitationChecker(session=session).check_resources(
        [
            {
                "type": "paper",
                "title": "t",
                "url": None,
                "doi": "10.1038/x",
                "verified": False,
                "format_valid": True,
            }
        ]
    )
    assert session.head_calls[0][0] == "https://doi.org/10.1038/x"


def test_arxiv_title_builds_the_abs_url():
    assert (
        check_url_for_resource(
            {"type": "preprint", "title": "arXiv preprint 2401.12345", "url": None, "doi": None}
        )
        == "https://arxiv.org/abs/2401.12345"
    )


def test_doi_wins_over_a_plain_url():
    assert (
        check_url_for_resource({"doi": "10.1/x", "url": "https://example.com/other"})
        == "https://doi.org/10.1/x"
    )


def test_resource_without_any_locator_is_skipped():
    assert (
        check_url_for_resource({"type": "url", "title": "nada", "url": None, "doi": None}) is None
    )
    session = FakeSession(statuses=[200])
    checked = CitationChecker(session=session).check_resources(
        [
            {
                "type": "url",
                "title": "nada",
                "url": None,
                "doi": None,
                "verified": False,
                "format_valid": False,
            }
        ]
    )
    assert checked[0]["verified"] is False
    assert session.head_calls == []


def test_non_http_schemes_are_never_probed():
    session = FakeSession(statuses=[200])
    CitationChecker(session=session).check_resources([resource("ftp://example.com/f")])
    assert session.head_calls == []


# --- enabling ---


def test_env_flag_disables_checking(monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")
    assert citation_checking_enabled() is False
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "1")
    assert citation_checking_enabled() is True


def test_missing_requests_disables_checking(monkeypatch):
    monkeypatch.setattr(citation_check, "REQUESTS_AVAILABLE", False)
    assert citation_checking_enabled() is False


# --- wiring: resources are checked where the speech lands ---


class CitingAgent:
    name = "Bot_1"
    stance = "support"
    role = "Proponent"

    def __init__(self, resources):
        self.resources = resources

    def generate_response(self, state, memory_context=None, extra_context=None):
        return "a cited claim", self.resources


def run_speech(agent, checker):
    state = create_initial_state(
        "citation checking", [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
    )
    node = create_agent_node(agent, citation_checker=checker)
    result = node(state)
    return [m for m in result.update["messages"] if m["agent_name"] == "Bot_1"][-1]


def test_agent_node_verifies_resources_as_they_land(local_url):
    agent = CitingAgent(
        [
            resource(f"{local_url}/ok", title="live source"),
            resource(f"{local_url}/missing", title="dead source"),
        ]
    )
    reply = run_speech(agent, CitationChecker())
    by_title = {r["title"]: r for r in reply["resources"]}
    assert by_title["live source"]["verified"] is True
    assert by_title["dead source"]["verified"] is False


def test_no_checker_leaves_the_old_honest_default():
    reply = run_speech(CitingAgent([resource("https://example.com/x")]), None)
    assert reply["resources"][0]["verified"] is False


def test_checker_crash_never_blocks_the_speech():
    class BrokenChecker:
        def check_resources(self, resources):
            raise RuntimeError("checker bug")

    reply = run_speech(CitingAgent([resource("https://example.com/x")]), BrokenChecker())
    assert "cited claim" in reply["content"]
    assert reply["resources"][0]["verified"] is False


# --- GUI badge ---


@pytest.fixture(scope="module")
def gui():
    app_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    spec = importlib.util.spec_from_file_location("agents_debate_gui_app_citation_test", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_source_badge_is_green_amber_red(gui):
    assert gui.source_badge({"verified": True, "format_valid": True}) == (
        "🟢",
        "existence-verified",
    )
    assert gui.source_badge({"verified": False, "format_valid": True}) == (
        "🟡",
        "format-checked only",
    )
    assert gui.source_badge({"verified": False, "format_valid": False}) == ("🔴", "malformed")
