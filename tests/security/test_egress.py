"""The one egress guard (``agents_debate/net/egress.py``; design 12 TB7, plan row 9.2).

Both the A2A client and the citation link checker resolve and connect through it: one lookup,
the socket dialled to the address that lookup returned, no redirect, and loopback, private,
link-local, CGNAT, NAT64, multicast and reserved answers refused. The loopback allow admits
loopback alone, is off by default, and no debate config can reach it. No test leaves the host.
"""

import socket

import pytest

from agents_debate.net import egress
from agents_debate.providers import a2a, create_provider
from agents_debate.utils import citation_check
from agents_debate.utils.citation_check import CitationChecker

REFUSED = [
    "127.0.0.1", "[::1]",  # loopback
    "10.0.0.1", "172.16.0.1", "192.168.1.1", "[fc00::1]", "[fd12:3456::1]",  # private
    "169.254.169.254", "[fe80::1]",  # link-local
    "100.64.0.1", "100.127.255.254",  # CGNAT
    "[64:ff9b::7f00:1]", "[64:ff9b::a00:1]", "[64:ff9b:1::a00:1]",  # NAT64
    "224.0.0.1", "[ff02::1]",  # multicast
    "[::7f00:1]", "[::ffff:0:7f00:1]", "[::ffff:127.0.0.1]", "[::ffff:10.0.0.1]",  # embedded v4
    "0.0.0.0", "240.0.0.1", "255.255.255.255", "[::]", "[fec0::1]", "[2002:7f00:1::]",
]  # fmt: skip


@pytest.fixture(autouse=True)
def no_connection(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("the guard must refuse before any socket is opened")

    monkeypatch.setattr(socket, "create_connection", refuse)


@pytest.mark.parametrize("host", REFUSED)
def test_every_non_public_address_is_refused(host):
    with pytest.raises(egress.Refused) as refused:
        egress.resolve(f"https://{host}/x")
    assert refused.value.reason == "address_not_allowed"


LOOPBACK = ("127.0.0.1", "[::1]", "[::ffff:127.0.0.1]")


@pytest.mark.parametrize("host", [h for h in REFUSED if h not in LOOPBACK])
def test_the_loopback_allow_admits_loopback_and_nothing_else(host):
    with pytest.raises(egress.Refused):
        egress.resolve(f"https://{host}/x", allow_loopback=True)
    with pytest.raises(egress.Refused):
        egress.resolve(f"http://{host}:8080/x", allow_loopback=True)


def test_the_loopback_allow_is_off_by_default_and_admits_a_local_test_server():
    with pytest.raises(egress.Refused):
        egress.resolve("http://127.0.0.1:8080/card")
    assert egress.resolve("http://127.0.0.1:8080/card", allow_loopback=True) == egress.Destination(
        "http", "127.0.0.1", 8080, "127.0.0.1"
    )


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("http://93.184.216.34/", "https_required"),
        ("https://93.184.216.34:8443/", "port_not_allowed"),
        ("https://user@93.184.216.34/", "bad_url"),
        ("https://:pw@93.184.216.34/", "bad_url"),
        ("ftp://93.184.216.34/", "bad_url"),
        ("https://93.184.216.34:99999/", "bad_url"),
        ("https:///nohost", "bad_url"),
    ],
)
def test_scheme_port_and_userinfo_rules(url, reason):
    with pytest.raises(egress.Refused) as refused:
        egress.resolve(url)
    assert refused.value.reason == reason


def test_a_public_address_passes_and_plain_http_only_where_the_caller_allows_it():
    assert egress.resolve("https://93.184.216.34/").address == "93.184.216.34"
    assert egress.resolve("http://93.184.216.34/", schemes=("http", "https")).port == 80


def test_one_private_answer_among_public_ones_refuses_the_host(monkeypatch):
    answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, 443))
               for a in ("93.184.216.34", "10.0.0.1")]  # fmt: skip
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_a, **_k: answers)
    with pytest.raises(egress.Refused):
        egress.resolve("https://mixed.example.test/")
    loopback_and_private = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, 80))
                            for a in ("127.0.0.1", "10.0.0.1")]  # fmt: skip
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_a, **_k: loopback_and_private)
    with pytest.raises(egress.Refused):
        egress.resolve("http://mixed.example.test:8080/", allow_loopback=True)


def test_an_unresolvable_host_is_refused(monkeypatch):
    def fail(*_a, **_k):
        raise socket.gaierror("no such host")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    with pytest.raises(egress.Refused) as refused:
        egress.resolve("https://nowhere.example.test/")
    assert refused.value.reason == "address_not_allowed"


def test_the_socket_goes_to_the_address_resolved_once(monkeypatch):
    lookups, dialled = [], []

    def resolve(host, port, *_a, **_k):
        lookups.append(host)  # a second lookup would rebind to loopback
        address = "93.184.216.34" if len(lookups) == 1 else "127.0.0.1"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]

    class Sock:
        def settimeout(self, seconds):
            dialled.append(seconds)

    def connect(address, timeout=None):
        dialled.append(address)
        return Sock()

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    found = egress.resolve("http://rebind.example.test/", schemes=("http",))
    monkeypatch.setattr(socket, "create_connection", connect)
    egress.connect(found, 1.0, 2.0)
    assert lookups == ["rebind.example.test"]
    assert dialled == [("93.184.216.34", 80), 2.0]


def test_the_a2a_switch_admits_loopback_only_and_only_as_exactly_1(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    for url in ("https://10.0.0.1/card", "http://192.168.1.1:8080/card",
                "https://169.254.169.254/card", "https://[64:ff9b::7f00:1]/card"):  # fmt: skip
        with pytest.raises(a2a.A2AError) as refused:
            a2a.fetch_card(url)
        assert refused.value.code == "AGENT_UNREACHABLE", url
        assert refused.value.reason in ("address_not_allowed", "https_required"), url
    for name, value in (("AD_A2A_ALLOW_LOOPBACK", "true"), ("AD_A2A_ALLOW_PRIVATE", "1")):
        monkeypatch.delenv("AD_A2A_ALLOW_LOOPBACK")
        monkeypatch.setenv(name, value)  # not exactly 1, or the old name (ruling F46)
        with pytest.raises(a2a.A2AError) as refused:
            a2a.fetch_card("http://127.0.0.1:9/card")
        assert refused.value.reason == "https_required", name


def test_no_debate_config_reaches_the_switch(monkeypatch):
    monkeypatch.delenv("AD_A2A_ALLOW_LOOPBACK", raising=False)
    for key in ("allow_loopback", "allow_private", "allow_private_networks"):
        with pytest.raises(ValueError):
            create_provider("a2a", **{key: True})
    seat = a2a.A2AProvider()
    seat.remote = a2a.Remote("http://127.0.0.1:9")
    assert seat.call_agent("speak").error == "AGENT_UNREACHABLE"


def test_the_link_checker_shares_the_guard():
    # Its test switch admits a loopback fixture, never a private address.
    checker = CitationChecker(allow_private_networks=True)
    checked = checker.check_resources(
        [{"url": u, "verified": False} for u in ("http://10.0.0.1/a", "http://224.0.0.1/a")]
    )
    assert [c["verified"] for c in checked] == [False, False]
    assert not citation_check._is_public_http_url("http://[::7f00:1]/")
    assert not citation_check._is_public_http_url("http://[64:ff9b:1::a00:1]/")
    assert citation_check._is_public_http_url("http://93.184.216.34/")
