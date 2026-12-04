"""Fixtures for the citation-check tests. No test here touches the internet."""

import socket
import threading
from http.server import ThreadingHTTPServer

import pytest

from tests.citations.support import SEEN_REQUESTS, _ProbeHandler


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
