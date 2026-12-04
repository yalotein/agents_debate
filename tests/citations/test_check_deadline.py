"""The citation link checker ends each check at a wall-clock limit (tier 1, loopback).

A socket timeout bounds each ``recv`` only, so a host that feeds its TLS handshake or its
headers one byte just inside it, or a lookup that never answers, would hold a check open long
past its read timeout. Each exchange runs under an ``egress.Deadline`` (connect plus read
seconds) and the lookup under ``LOOKUP_SECONDS``, as the A2A client does (W9-01).
"""

import socket
import time

import pytest

from agents_debate.utils import citation_check
from agents_debate.utils.citation_check import CitationChecker
from tests.a2a.test_a2a_limits import drip


@pytest.mark.parametrize(
    ("scheme", "payload"),
    [("http", b"HTTP/1.1 200 OK\r\nX-Slow: " + b"y" * 60 + b"\r\n\r\n"),  # slow headers
     ("https", b"\x16\x03\x03\x40\x00" + b"\x00" * 60)],  # a slow TLS handshake record
)  # fmt: skip
def test_a_host_that_dribbles_its_answer_is_cut_off_at_the_limit(scheme, payload):
    url, stop = drip(payload, scheme, gap=0.2)
    checker = CitationChecker(timeout=(0.5, 0.5), allow_private_networks=True)
    started = time.monotonic()
    try:
        checked = checker.check_resources([{"url": url, "verified": False}])
    finally:
        stop()
    assert checked[0]["verified"] is None  # a cut-off exchange is no answer: not checked (DISC-10)
    assert time.monotonic() - started < 1.6


def test_a_lookup_that_never_answers_is_cut_off(monkeypatch):
    def hang(*_args, **_kwargs):
        time.sleep(3)
        raise socket.gaierror("too late")

    monkeypatch.setattr(socket, "getaddrinfo", hang)
    monkeypatch.setattr(citation_check, "LOOKUP_SECONDS", 0.3)
    started = time.monotonic()
    checked = CitationChecker().check_resources([{"url": "https://slow.example/a"}])
    assert checked[0].get("verified") is False
    assert time.monotonic() - started < 1.0
