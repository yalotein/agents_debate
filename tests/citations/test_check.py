"""Citation existence checks (plan M5.2).

`verified` on a Resource means an HTTP fetch actually confirmed the cited
thing exists; `format_valid` only means the shape looked right. These tests
pin the bounded fetch layer and its wiring where speeches land. A local
threaded http.server stands in for the web — no test touches the internet.
"""

import ssl
import socket
import threading
import time

import pytest

requests = pytest.importorskip("requests", reason="citation checks need requests")

from agents_debate.utils import citation_check  # noqa: E402
from agents_debate.utils.citation_check import (  # noqa: E402
    CitationChecker,
    DEFAULT_MAX_WORKERS,
)
from tests.citations.support import (  # noqa: E402
    SEEN_REQUESTS,
    FakeResponse,
    FakeSession,
    resource,
)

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


def test_slow_response_times_out_as_not_checked(local_url):
    checked = CitationChecker(timeout=(0.05, 0.05), allow_private_networks=True).check_resources(
        [resource(f"{local_url}/slow")]
    )
    assert checked[0]["verified"] is None  # a timeout is no answer: not checked, never False


def test_ranged_get_does_not_download_oversized_body(local_url):
    checked = CitationChecker(allow_private_networks=True).check_resources(
        [resource(f"{local_url}/no-head-large")]
    )
    assert checked[0]["verified"] is True
    gets = [s for s in SEEN_REQUESTS if s[0] == "GET" and s[1] == "/no-head-large"]
    assert gets and gets[0][2] == "bytes=0-0"


# --- offline unit probes with a fake session ---


class ExplodingSession:
    def head(self, url, **kwargs):
        raise requests.exceptions.ConnectTimeout("socket unreachable")

    def get(self, url, **kwargs):
        raise requests.exceptions.ConnectTimeout("socket unreachable")


def test_network_exception_is_caught_not_raised():
    checker = CitationChecker(session=ExplodingSession(), allow_private_networks=True)
    checked = checker.check_resources([resource("https://example.com/paper")])
    assert checked[0]["verified"] is None
    assert "https://example.com/paper" not in checker._cache  # a later speech may try again


def test_tls_validation_error_fails_closed_on_pinned_transport(monkeypatch):
    class DummySocket:
        def close(self):
            pass

    class BrokenTLSContext:
        def wrap_socket(self, sock, server_hostname, do_handshake_on_connect=True):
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
    assert checked[0]["verified"] is None  # no HTTP answer: not checked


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


def test_per_speech_cap_bounds_the_request_count():
    session = FakeSession(statuses=[200, 404, 200, 200])
    checker = CitationChecker(max_checks=2, session=session, allow_private_networks=True)
    checked = checker.check_resources([resource(f"https://example.com/{i}") for i in range(4)])
    assert len(session.head_calls) == 2, "only the first max_checks resources may spend a request"
    assert [r["verified"] for r in checked] == [True, False, None, None]  # past it: not checked
    again = checker.check_resources([resource(f"https://example.com/{i}") for i in range(4)])
    assert len(session.head_calls) == 4, "the next speech has its own budget"
    assert [r["verified"] for r in again] == [True, False, True, True]


def test_cache_hit_does_not_spend_the_cap():
    session = FakeSession(statuses=[200])
    checker = CitationChecker(max_checks=1, session=session, allow_private_networks=True)
    checked = checker.check_resources(
        [resource("https://example.com/same"), resource("https://example.com/same")]
    )
    assert len(session.head_calls) == 1
    assert [r["verified"] for r in checked] == [True, True]


@pytest.mark.parametrize("max_checks", [-1, 5])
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
    assert [item["verified"] for item in checked] == [True] * 4 + [None] * 4  # per-speech cap
    assert session.max_in_flight == DEFAULT_MAX_WORKERS == 4
