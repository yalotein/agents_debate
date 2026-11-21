"""Citation existence checks (plan M5.2).

`verified` on a Resource means an HTTP fetch actually confirmed the cited
thing exists; `format_valid` only means the shape looked right. These tests
pin the bounded fetch layer and its wiring where speeches land. A local
threaded http.server stands in for the web — no test touches the internet.
"""

import importlib.util
import http.client
import ssl
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

requests = pytest.importorskip("requests", reason="citation checks need requests")

from agents_debate.core.state import (  # noqa: E402
    create_initial_state,
    create_message,
    parse_resource_block,
)
from agents_debate.nodes.agent_node import create_agent_node  # noqa: E402
from agents_debate.utils import citation_check  # noqa: E402
from agents_debate.utils.export import DebateExporter  # noqa: E402
from agents_debate.utils.citation_check import (  # noqa: E402
    CitationChecker,
    DEFAULT_MAX_WORKERS,
    check_url_for_resource,
    citation_checking_enabled,
)

SEEN_REQUESTS = []


class _ProbeHandler(BaseHTTPRequestHandler):
    """/ok -> 200; /no-head -> HEAD 405 (forces the ranged GET); /missing -> 404."""

    def do_HEAD(self):
        SEEN_REQUESTS.append((self.command, self.path, self.headers.get("Range")))
        if self.path == "/slow":
            time.sleep(0.2)
            self.send_response(200)
            self.send_header("Content-Length", "1")
            self.end_headers()
        elif self.path in {"/no-head", "/no-head-large"}:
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
        elif self.path == "/no-head-large":
            # Simulate a server ignoring Range. The checker must consume only
            # response headers and close without downloading this declared body.
            self.send_response(200)
            self.send_header("Content-Length", str(2**40))
            self.end_headers()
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


@pytest.fixture(autouse=True)
def fake_external_dns(monkeypatch):
    """Keep fake-session probes offline while treating their host as public."""
    original = socket.getaddrinfo

    def resolve(host, port, *args, **kwargs):
        if host in {"example.com", "doi.org"}:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]
        return original(host, port, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", resolve)


def resource(url, **overrides):
    base = {"type": "url", "title": url, "url": url, "verified": False, "format_valid": True}
    base.update(overrides)
    return base


# --- live probes against the local server ---


def test_head_200_marks_verified(local_url):
    checked = CitationChecker(allow_private_networks=True).check_resources(
        [resource(f"{local_url}/ok")]
    )
    assert checked[0]["verified"] is True


def test_404_stays_unverified(local_url):
    checked = CitationChecker(allow_private_networks=True).check_resources(
        [resource(f"{local_url}/missing")]
    )
    assert checked[0]["verified"] is False


def test_head_rejected_falls_back_to_ranged_get(local_url):
    checked = CitationChecker(allow_private_networks=True).check_resources(
        [resource(f"{local_url}/no-head")]
    )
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


def test_slow_response_times_out_without_verifying(local_url):
    checked = CitationChecker(timeout=(0.05, 0.05), allow_private_networks=True).check_resources(
        [resource(f"{local_url}/slow")]
    )
    assert checked[0]["verified"] is False


def test_ranged_get_does_not_download_oversized_body(local_url):
    checked = CitationChecker(allow_private_networks=True).check_resources(
        [resource(f"{local_url}/no-head-large")]
    )
    assert checked[0]["verified"] is True
    gets = [s for s in SEEN_REQUESTS if s[0] == "GET" and s[1] == "/no-head-large"]
    assert gets and gets[0][2] == "bytes=0-0"


# --- offline unit probes with a fake session ---


class FakeResponse:
    def __init__(self, status_code, headers=None):
        self.status_code = status_code
        self.headers = headers or {}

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
    checked = CitationChecker(
        session=ExplodingSession(), allow_private_networks=True
    ).check_resources([resource("https://example.com/paper")])
    assert checked[0]["verified"] is False


def test_tls_validation_error_fails_closed_on_pinned_transport(monkeypatch):
    class DummySocket:
        def close(self):
            pass

    class BrokenTLSContext:
        def wrap_socket(self, sock, server_hostname):
            raise ssl.SSLError("certificate validation failed")

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        ],
    )
    monkeypatch.setattr(socket, "create_connection", lambda *args, **kwargs: DummySocket())
    monkeypatch.setattr(citation_check.ssl, "create_default_context", BrokenTLSContext)

    checked = CitationChecker(timeout=(0.1, 0.1)).check_resources(
        [resource("https://tls-fail.example.test/paper")]
    )
    assert checked[0]["verified"] is False


def test_redirect_loop_stops_at_the_bounded_hop_limit(monkeypatch):
    monkeypatch.setattr(citation_check, "_is_public_http_url", lambda _url: True)

    class LoopSession:
        def __init__(self):
            self.head_calls = []

        def head(self, url, **kwargs):
            self.head_calls.append(url)
            return FakeResponse(302, {"Location": "/same"})

        def get(self, url, **kwargs):
            raise AssertionError("unexpected ranged GET")

    session = LoopSession()
    checked = CitationChecker(session=session).check_resources(
        [resource("https://example.com/same")]
    )
    assert checked[0]["verified"] is False
    assert len(session.head_calls) == 6  # initial request plus at most five redirects


def test_per_debate_cap_bounds_the_request_count():
    session = FakeSession(statuses=[200, 200])
    checker = CitationChecker(max_checks=2, session=session, allow_private_networks=True)
    checked = checker.check_resources([resource(f"https://example.com/{i}") for i in range(4)])
    assert len(session.head_calls) == 2, "only the first max_checks resources may spend a request"
    assert [r["verified"] for r in checked] == [True, True, False, False]


def test_cache_hit_does_not_spend_the_cap():
    session = FakeSession(statuses=[200])
    checker = CitationChecker(max_checks=1, session=session, allow_private_networks=True)
    checked = checker.check_resources(
        [resource("https://example.com/same"), resource("https://example.com/same")]
    )
    assert len(session.head_calls) == 1
    assert [r["verified"] for r in checked] == [True, True]


@pytest.mark.parametrize("max_checks", [-1, 9])
def test_citation_probe_budget_cannot_be_increased_or_negative(max_checks):
    with pytest.raises(ValueError, match="max_checks must be between"):
        CitationChecker(max_checks=max_checks)


def test_default_citation_probe_rejects_dns_answers_mixed_with_private_ips(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 80)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 80)),
        ],
    )
    socket_targets = []

    def connect(address, timeout=None, **kwargs):
        socket_targets.append(address)
        raise AssertionError("no socket may be opened for mixed public/private DNS")

    monkeypatch.setattr(socket, "create_connection", connect)
    checked = CitationChecker().check_resources(
        [resource("http://mixed-dns.attacker.test/metadata")]
    )

    assert checked[0]["verified"] is False
    assert socket_targets == []


@pytest.mark.parametrize("timeout", [0, -1, 31, (5, 31), (1, 2, 3), [1, 2]])
def test_citation_probe_timeout_is_bounded(timeout):
    with pytest.raises(ValueError, match="citation timeout values"):
        CitationChecker(timeout=timeout)


@pytest.mark.parametrize("timeout", [30, (30, 30)])
def test_citation_probe_accepts_thirty_second_timeout_ceiling(timeout):
    assert CitationChecker(timeout=timeout).timeout == timeout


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
    checked = CitationChecker(session=session, allow_private_networks=True).check_resources(
        [resource(f"https://example.com/{i}") for i in range(3)]
    )
    assert [r["verified"] for r in checked] == [True, True, True]
    assert session.max_in_flight > 1, "existence probes must overlap, not run one-by-one"


def test_probe_fanout_never_exceeds_documented_worker_limit():
    class BarrierSession:
        def __init__(self):
            self.barrier = threading.Barrier(DEFAULT_MAX_WORKERS)
            self.lock = threading.Lock()
            self.in_flight = 0
            self.max_in_flight = 0

        def head(self, url, **kwargs):
            with self.lock:
                self.in_flight += 1
                self.max_in_flight = max(self.max_in_flight, self.in_flight)
            try:
                self.barrier.wait(timeout=3)
                return FakeResponse(200)
            finally:
                with self.lock:
                    self.in_flight -= 1

        def get(self, url, **kwargs):
            raise AssertionError("unexpected ranged GET")

    session = BarrierSession()
    checked = CitationChecker(session=session, allow_private_networks=True).check_resources(
        [resource(f"https://example.com/concurrency-{i}") for i in range(8)]
    )

    assert len(checked) == 8
    assert all(item["verified"] for item in checked)
    assert session.max_in_flight == DEFAULT_MAX_WORKERS == 4


# --- URL building ---


def test_doi_resource_checks_the_doi_org_url():
    session = FakeSession(statuses=[200])
    CitationChecker(session=session, allow_private_networks=True).check_resources(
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


@pytest.mark.parametrize(
    ("doi", "http_status", "format_valid", "verified"),
    [
        ("10.99/short", 200, False, False),
        ("10.1234/unresolved.1", 404, True, False),
        ("10.1234/resolved.1", 200, True, True),
    ],
)
def test_doi_shape_and_resolution_stay_separate(doi, http_status, format_valid, verified):
    item = parse_resource_block(
        "Type: paper\n"
        "Title: DOI resolution distinction\n"
        f"DOI: {doi}\n"
        "URL: https://example.com/fallback\n"
    )
    session = FakeSession(statuses=[http_status])

    checked = CitationChecker(session=session, allow_private_networks=True).check_resources([item])

    assert checked[0]["format_valid"] is format_valid
    assert checked[0]["verified"] is verified
    if format_valid:
        assert session.head_calls[0][0] == f"https://doi.org/{doi}"
    else:
        assert session.head_calls == []


def test_resource_without_any_locator_is_skipped():
    assert (
        check_url_for_resource({"type": "url", "title": "nada", "url": None, "doi": None}) is None
    )
    session = FakeSession(statuses=[200])
    checked = CitationChecker(session=session, allow_private_networks=True).check_resources(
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


def test_private_ip_literal_is_rejected_before_request():
    session = FakeSession(statuses=[200])
    checked = CitationChecker(session=session).check_resources([resource("http://127.0.0.1/admin")])
    assert checked[0]["verified"] is False
    assert session.head_calls == []


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://10.0.0.1/admin",
        "http://172.16.0.1/admin",
        "http://172.31.255.254/admin",
        "http://192.168.0.1/admin",
        "http://192.168.255.255/admin",
        "http://100.64.0.1/admin",
        "http://169.254.1.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://0.0.0.0/admin",
        "http://255.255.255.255/admin",
        "http://[::1]/admin",
        "http://[::]/admin",
        "http://[fc00::1]/admin",
        "http://[fd12:3456::1]/admin",
        "http://[fe80::1]/admin",
        "http://[fe80::1234]/admin",
        "http://[::ffff:127.0.0.1]/admin",
        "http://[::ffff:10.0.0.1]/admin",
        "http://[::ffff:169.254.169.254]/admin",
        "https://[::ffff:192.168.1.1]/admin",
    ],
)
def test_default_transport_rejects_non_global_ip_classes_before_connect(url, monkeypatch):
    def unexpected_connect(*args, **kwargs):
        raise AssertionError("non-global IP must be rejected before socket creation")

    monkeypatch.setattr(socket, "create_connection", unexpected_connect)
    checked = CitationChecker().check_resources([resource(url)])

    assert checked[0]["verified"] is False


def test_link_guard_refuses_nat64_and_non_web_ports():
    # NAT64 64:ff9b::7f00:1 reaches 127.0.0.1 on a NAT64 network; ipaddress calls it global.
    assert not citation_check._is_public_http_url("http://[64:ff9b::7f00:1]/admin")
    assert not citation_check._is_public_http_url("http://93.184.216.34:22/")
    assert citation_check._is_public_http_url("https://93.184.216.34/")


def test_dns_resolving_to_private_address_is_rejected(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.2.3.4", 80))],
    )
    session = FakeSession(statuses=[200])
    checked = CitationChecker(session=session).check_resources(
        [resource("http://attacker.test/admin")]
    )
    assert checked[0]["verified"] is False
    assert session.head_calls == []


def test_default_transport_dials_the_dns_answer_that_was_validated(monkeypatch):
    resolutions = []
    socket_targets = []

    def resolve(host, port, *args, **kwargs):
        resolutions.append(host)
        # A second lookup would rebind to loopback. The checker must never ask
        # DNS again after validating this public answer.
        address = "93.184.216.34" if len(resolutions) == 1 else "127.0.0.1"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]

    def connect(address, timeout=None, **kwargs):
        socket_targets.append(address)
        raise OSError("test stops before external network access")

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket, "create_connection", connect)

    checked = CitationChecker(timeout=(0.1, 0.1)).check_resources(
        [resource("http://rebind.attacker.test/path")]
    )

    assert checked[0]["verified"] is False
    assert resolutions == ["rebind.attacker.test"]
    assert socket_targets == [("93.184.216.34", 80)]


def test_pinned_https_transport_keeps_origin_hostname_for_tls(monkeypatch):
    seen = {}

    class DummySocket:
        def settimeout(self, _timeout):
            pass

        def close(self):
            pass

    class DummyTLSContext:
        def wrap_socket(self, sock, server_hostname):
            seen["server_hostname"] = server_hostname
            return sock

    class DummyHTTPResponse:
        status = 200
        headers = {}

        def close(self):
            pass

    monkeypatch.setattr(citation_check.ssl, "create_default_context", DummyTLSContext)

    def connect(address, timeout=None, **kwargs):
        seen["socket_target"] = address
        return DummySocket()

    monkeypatch.setattr(socket, "create_connection", connect)
    monkeypatch.setattr(http.client.HTTPConnection, "request", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        http.client.HTTPConnection, "getresponse", lambda _self: DummyHTTPResponse()
    )

    response = citation_check._PinnedSession().head(
        "https://papers.example.test/article",
        timeout=(0.1, 0.1),
        pinned_address="93.184.216.34",
    )
    response.close()

    assert seen == {
        "server_hostname": "papers.example.test",
        "socket_target": ("93.184.216.34", 443),
    }


def test_redirect_to_loopback_is_rejected_without_following(monkeypatch):
    monkeypatch.setattr(
        citation_check, "_is_public_http_url", lambda url: url.startswith("https://")
    )

    class RedirectSession:
        def __init__(self):
            self.head_calls = []

        def head(self, url, **kwargs):
            self.head_calls.append((url, kwargs))
            return FakeResponse(302, {"Location": "http://127.0.0.1:8080/admin"})

        def get(self, url, **kwargs):
            raise AssertionError("unexpected ranged GET")

    session = RedirectSession()
    checked = CitationChecker(session=session).check_resources(
        [resource("https://public.example.test/start")]
    )
    assert checked[0]["verified"] is False
    assert len(session.head_calls) == 1
    assert session.head_calls[0][1]["allow_redirects"] is False


def test_public_redirect_is_revalidated_and_followed_manually(monkeypatch):
    monkeypatch.setattr(
        citation_check, "_is_public_http_url", lambda url: url.startswith("https://")
    )

    class RedirectSession:
        def __init__(self):
            self.head_calls = []

        def head(self, url, **kwargs):
            self.head_calls.append((url, kwargs))
            if len(self.head_calls) == 1:
                return FakeResponse(302, {"Location": "https://destination.example.test/final"})
            return FakeResponse(200)

        def get(self, url, **kwargs):
            raise AssertionError("unexpected ranged GET")

    session = RedirectSession()
    checked = CitationChecker(session=session).check_resources(
        [resource("https://public.example.test/start")]
    )
    assert checked[0]["verified"] is True
    assert [call[0] for call in session.head_calls] == [
        "https://public.example.test/start",
        "https://destination.example.test/final",
    ]
    assert all(call[1]["allow_redirects"] is False for call in session.head_calls)


def test_default_session_does_not_use_ambient_proxy_environment():
    assert CitationChecker()._session.trust_env is False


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
    reply = run_speech(agent, CitationChecker(allow_private_networks=True))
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


def test_probe_budget_is_shared_across_a_complete_multi_round_debate(
    tmp_path, monkeypatch, local_url
):
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.core.message_gateway import reset_message_gateway
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate import orchestrator as orchestrator_module

    reset_message_gateway()
    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "1")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))

    class OfflineLLM:
        def generate(self, prompt, system_prompt=None, temperature=0.7):
            if "objective and comprehensive conclusion" in prompt:
                return "The local synthetic debate completed; its claims remain unverified."
            return "Synthetic moderator response."

        def generate_structured(self, prompt, schema, system_prompt=None):
            raise AssertionError("the debate disables early termination")

    class MultiRoundCitingAgent:
        def __init__(self, name, stance, offset):
            self.name = name
            self.stance = stance
            self.role = "reviewer"
            self.offset = offset
            self.speeches = 0

        def generate_response(self, state, memory_context=None, extra_context=None):
            start = self.offset + self.speeches * 3
            self.speeches += 1
            resources = [
                resource(f"{local_url}/source-{index}") for index in range(start, start + 3)
            ]
            return "A synthetic citation-heavy speech.", resources

    checker = CitationChecker(allow_private_networks=True)
    monkeypatch.setattr(orchestrator_module, "create_llm_client", lambda **kwargs: OfflineLLM())
    monkeypatch.setattr(
        orchestrator_module.citation_check, "citation_checking_enabled", lambda: True
    )
    monkeypatch.setattr(orchestrator_module.citation_check, "CitationChecker", lambda: checker)

    config = DebateConfig(
        topic="Does a two-round local fixture preserve a shared citation budget?",
        agents=[
            AgentConfig(name="Pro", stance="support", role="proponent"),
            AgentConfig(name="Con", stance="oppose", role="reviewer"),
        ],
        termination=TerminationConfig(max_rounds=2, enable_early_termination=False),
        enable_research=False,
    )
    agents = {
        "Pro": MultiRoundCitingAgent("Pro", "support", 0),
        "Con": MultiRoundCitingAgent("Con", "oppose", 6),
    }
    orchestrator = DebateOrchestrator(use_provider_agent=False, post_speech_delay=0)
    orchestrator.setup(config, prebuilt_agents=agents)
    result = orchestrator.run_debate()

    assert result["success"] is True
    speeches = [message for message in result["state"]["messages"] if message["role"] == "agent"]
    assert len(speeches) == 4
    assert sum(len(message["resources"]) for message in speeches) == 12
    assert checker.requests_sent == 8
    all_resources = [resource for message in speeches for resource in message["resources"]]
    assert sum(resource["verified"] for resource in all_resources) == 8
    assert sum(not resource["verified"] for resource in all_resources) == 4
    assert len([request for request in SEEN_REQUESTS if request[0] == "HEAD"]) == 8


def test_full_offline_debate_survives_research_and_citation_failures(tmp_path, monkeypatch, capsys):
    """Research/network failures are visible, but do not discard a full debate."""
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.core.message_gateway import reset_message_gateway
    from agents_debate.orchestrator import DebateOrchestrator

    reset_message_gateway()
    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "1")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))

    class OfflineLLM:
        def generate(self, prompt, system_prompt=None, temperature=0.7):
            # Key on the research system prompt, a stable marker, not on prompt prose.
            if (system_prompt or "").startswith("You are a research analyst"):
                raise ConnectionError("simulated offline research failure")
            if "objective and comprehensive conclusion" in prompt:
                return (
                    "The synthetic debate contains no verified attendance or cost data; "
                    "the factual outcome remains undetermined."
                )
            return (
                "A limited library-hours pilot could be considered, but this is a hypothesis, "
                "not verified data. DOI: 10.1234/offline.1"
            )

        def generate_structured(self, prompt, schema, system_prompt=None):
            raise AssertionError("one-round offline test must not call flow termination")

    from agents_debate import orchestrator as orchestrator_module

    dns_attempts = []

    def fail_dns(host, port, *args, **kwargs):
        dns_attempts.append(host)
        raise socket.gaierror("simulated offline DNS outage")

    checker = CitationChecker()
    monkeypatch.setattr(socket, "getaddrinfo", fail_dns)
    monkeypatch.setattr(orchestrator_module, "create_llm_client", lambda **kwargs: OfflineLLM())
    monkeypatch.setattr(
        orchestrator_module.citation_check, "citation_checking_enabled", lambda: True
    )
    monkeypatch.setattr(orchestrator_module.citation_check, "CitationChecker", lambda: checker)

    config = DebateConfig(
        topic="Should a neighborhood library pilot one late opening?",
        agents=[
            AgentConfig(name="Access Advocate", stance="support", role="access advocate"),
            AgentConfig(name="Operations Reviewer", stance="oppose", role="cost reviewer"),
        ],
        termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
        enable_research=True,
    )
    orchestrator = DebateOrchestrator(use_provider_agent=False, post_speech_delay=0)
    orchestrator.setup(config)
    result = orchestrator.run_debate()

    assert result["success"] is True
    state = result["state"]
    speeches = [message for message in state["messages"] if message["role"] == "agent"]
    assert {message["agent_name"] for message in speeches} == {
        "Access Advocate",
        "Operations Reviewer",
    }
    assert len(speeches) == 2
    assert all(message["resources"][0]["verified"] is False for message in speeches)
    assert any(message["agent_name"] == "Judge" for message in state["messages"])

    output = capsys.readouterr().out
    assert output.count("Research generation failed; details omitted") == 2
    assert "Citation existence checks on" in output
    assert dns_attempts == ["doi.org"]
    assert checker.requests_sent == 1  # the shared DOI cache prevents a second lookup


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
        "URL responded (not fact-checked)",
    )
    assert gui.source_badge({"verified": False, "format_valid": True}) == (
        "🟡",
        "Format checked only (not fetched)",
    )
    assert gui.source_badge({"verified": False, "format_valid": False}) == (
        "🔴",
        "Malformed locator",
    )
    assert gui.source_badge({"verified": True, "format_valid": False}) == (
        "🔴",
        "Malformed locator",
    )
    assert gui.source_badge({"verified": True, "format_valid": True}, "中文") == (
        "🟢",
        "URL 响应正常（非事实核验）",
    )
    assert gui.source_badge({"verified": False, "format_valid": True}, "中文") == (
        "🟡",
        "仅格式检查（未访问）",
    )
    assert gui.LANGUAGES["中文"].keys() == gui.LANGUAGES["English"].keys()
    assert "不代表观点一致" in gui.LANGUAGES["中文"]["round_overlap_help"]
    assert "not agreement" in gui.LANGUAGES["English"]["round_overlap_help"]


def test_bilingual_citation_docs_preserve_export_status_semantics():
    root = Path(__file__).resolve().parents[1]
    english = (root / "docs" / "resource_citations.md").read_text(encoding="utf-8")
    chinese = (root / "docs" / "resource_citations_zh.md").read_text(encoding="utf-8")

    for document in (english, chinese):
        assert "verified" in document
        assert "format_valid" in document
        assert "JSON" in document
    assert "not a check of the cited content" in english
    assert "不等于核实引用内容或事实" in chinese


def test_archive_reload_renders_source_verification_levels(tmp_path, monkeypatch, gui):
    from contextlib import nullcontext
    from types import SimpleNamespace

    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    state = create_initial_state(
        "Persisted citation states",
        [{"name": "Agent", "stance": "support", "role": "reviewer"}],
        {},
    )
    state["messages"] = [
        create_message(
            "Agent",
            "Three citations at distinct verification levels.",
            state,
            resources=[
                resource("https://example.com/verified", title="Verified", verified=True),
                resource("https://example.com/format", title="Format only", verified=False),
                resource("malformed", title="Malformed", verified=False, format_valid=False),
            ],
        )
    ]
    archive_path = DebateExporter.export_to_json(state)
    archived = gui._load_archived_result(archive_path)
    assert archived is not None
    assert archived["summary"]["consensus_measured"] is False

    calls = []

    class FakeStreamlit:
        session_state = SimpleNamespace(
            language="English",
            archive_save_error=False,
            debate_result=archived,
            debate_finished=True,
        )

        def columns(self, count):
            return [nullcontext() for _ in range(count)]

        def expander(self, *_args, **_kwargs):
            calls.append(("expander", *_args))
            return nullcontext()

        def button(self, *_args, **_kwargs):
            return False

        def __getattr__(self, name):
            return lambda *args, **_kwargs: calls.append((name, *args))

    monkeypatch.setattr(gui, "_scan_archived_debates", lambda: ([], 0))
    fake_streamlit = FakeStreamlit()
    monkeypatch.setattr(gui, "st", fake_streamlit)
    gui.page_result()

    rendered = [args[0] for name, *args in calls if name in {"caption", "markdown"}]
    assert any(
        call[0] == "metric" and call[1:3] == ("Round vocabulary overlap", "n/a") for call in calls
    )
    assert any(call[0] == "expander" and "📚 Cited sources (3)" in call[1] for call in calls)
    assert any(
        "🟢 Verified · URL responded (not fact-checked) · https://example.com/verified" in text
        for text in rendered
    )
    assert any(
        "🟡 Format only · Format checked only (not fetched) · https://example.com/format" in text
        for text in rendered
    )
    assert any("🔴 Malformed · Malformed locator · malformed" in text for text in rendered)


def test_disabled_checking_stays_unverified_through_debate_archive_and_badge(
    tmp_path, monkeypatch, gui
):
    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate import orchestrator as orchestrator_module

    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))

    class OfflineLLM:
        def generate(self, prompt, system_prompt=None, temperature=0.7):
            if "objective and comprehensive conclusion" in prompt:
                return "Synthetic conclusion; cited sources were not fetched."
            return "Synthetic moderator response."

        def generate_structured(self, prompt, schema, system_prompt=None):
            raise AssertionError("the debate disables early termination")

    def unexpected_checker():
        raise AssertionError("disabled existence checking must not create a checker")

    class NamedCitingAgent(CitingAgent):
        def __init__(self, name, stance, resources):
            super().__init__(resources)
            self.name = name
            self.stance = stance
            self.role = "fixture debater"

    monkeypatch.setattr(orchestrator_module, "create_llm_client", lambda **kwargs: OfflineLLM())
    monkeypatch.setattr(orchestrator_module.citation_check, "CitationChecker", unexpected_checker)
    agents = {
        "Pro": NamedCitingAgent(
            "Pro",
            "support",
            [resource("https://example.com/disabled", title="not fetched", format_valid=True)],
        ),
        "Con": NamedCitingAgent(
            "Con",
            "oppose",
            [resource("https://example.com/also-disabled", title="also not fetched")],
        ),
    }
    config = DebateConfig(
        topic="Are disabled citation checks honestly represented?",
        agents=[
            AgentConfig(name="Pro", stance="support", role="proponent"),
            AgentConfig(name="Con", stance="oppose", role="reviewer"),
        ],
        termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
        enable_research=False,
    )
    orchestrator = DebateOrchestrator(use_provider_agent=False, post_speech_delay=0)
    orchestrator.setup(config, prebuilt_agents=agents)
    result = orchestrator.run_debate()

    assert result["success"] is True
    assert result["export_path"]
    assert all(
        resource["verified"] is False
        for message in result["state"]["messages"]
        for resource in message.get("resources", [])
    )
    archived = gui._load_archived_result(result["export_path"])
    assert archived is not None
    resources = gui.result_resources(archived)
    assert len(resources) == 2
    assert all(item["verified"] is False for item in resources)
    assert all(
        gui.source_badge(item) == ("🟡", "Format checked only (not fetched)") for item in resources
    )
