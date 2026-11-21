"""Helpers for the citation-check tests: a local web stand-in and fake sessions."""

import time
from http.server import BaseHTTPRequestHandler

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


def resource(url, **overrides):
    base = {"type": "url", "title": url, "url": url, "verified": False, "format_valid": True}
    base.update(overrides)
    return base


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
