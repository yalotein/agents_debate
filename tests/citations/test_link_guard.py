"""Citation checks: URL building and the link guard (plan M5.2; DSEC-11).

Which URL a resource is checked at, and which addresses, schemes, ports and
redirects the probe refuses before it connects. No test touches the internet.
"""

import http.client
import socket

import pytest

requests = pytest.importorskip("requests", reason="citation checks need requests")

from agents_debate.citations.resources import parse_resource_block  # noqa: E402
from agents_debate.utils import citation_check  # noqa: E402
from agents_debate.utils.citation_check import (  # noqa: E402
    CitationChecker,
    check_url_for_resource,
    citation_checking_enabled,
)
from tests.citations.support import (  # noqa: E402
    FakeResponse,
    FakeSession,
    resource,
)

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

    assert checked[0]["verified"] is None  # the connect failed: not checked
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
        def wrap_socket(self, sock, server_hostname, do_handshake_on_connect=True):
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
