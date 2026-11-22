"""The runner's load caps on a2a seats (design 11 section 9.2; tier 1, loopback).

One turn in flight per agent, at most 4 outbound calls at once per workspace and 16 per
runner. A turn that cannot get a slot within its deadline fails ``AGENT_TIMEOUT``. The seats
are bound the way the runner binds them (``runner.seats.bind``).
"""

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agents_debate.providers import a2a
from agents_debate.runner.seats import bind


class Busy(ThreadingHTTPServer):
    """Answers every send with a message after ``hold`` seconds; counts calls at once."""

    daemon_threads, request_queue_size = True, 64

    def __init__(self, hold: float) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.hold, self.now, self.most, self.lock = hold, 0, 0, threading.Lock()


class Handler(BaseHTTPRequestHandler):
    server: Busy

    def do_POST(self) -> None:  # noqa: N802
        self.rfile.read(int(self.headers["Content-Length"]))
        with self.server.lock:
            self.server.now += 1
            self.server.most = max(self.server.most, self.server.now)
        time.sleep(self.server.hold)
        with self.server.lock:
            self.server.now -= 1
        body = json.dumps({"message": {"parts": [{"text": "a reply"}]}}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        pass


@pytest.fixture
def busy(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    servers = []

    def start(hold: float) -> Busy:
        server = Busy(hold)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return server

    yield start
    for server in servers:
        server.shutdown()


def seat(server: Busy, agent: str, workspace: str, deadline: float = 30) -> a2a.A2AProvider:
    made = a2a.A2AProvider()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    bind(made, (url, None, None, None, agent, workspace), uuid.uuid4().hex)
    made.deadline_s = deadline
    return made


def speak_all(seats: list[a2a.A2AProvider]) -> list:
    with ThreadPoolExecutor(len(seats)) as pool:
        return list(pool.map(lambda s: s.call_agent("speak"), seats))


def test_one_turn_in_flight_per_agent(busy):
    server, agent, workspace = busy(0.3), uuid.uuid4().hex, uuid.uuid4().hex
    results = speak_all([seat(server, agent, workspace) for _ in range(3)])
    assert [r.success for r in results] == [True] * 3
    assert server.most == 1


def test_a_turn_that_gets_no_slot_within_its_deadline_times_out(busy):
    server, agent, workspace = busy(2.0), uuid.uuid4().hex, uuid.uuid4().hex
    first = seat(server, agent, workspace)
    running = threading.Thread(target=first.call_agent, args=("speak",))
    running.start()
    time.sleep(0.2)
    started = time.monotonic()
    late = seat(server, agent, workspace, deadline=0.5).call_agent("speak")
    assert late.error == "AGENT_TIMEOUT" and time.monotonic() - started < 1.5
    running.join()
    assert server.most == 1  # the late turn never reached the agent


def test_at_most_four_calls_per_workspace(busy):
    server, workspace = busy(0.5), uuid.uuid4().hex
    results = speak_all([seat(server, uuid.uuid4().hex, workspace) for _ in range(6)])
    assert [r.success for r in results] == [True] * 6
    assert server.most == a2a.WORKSPACE_CALLS == 4


def test_at_most_sixteen_calls_per_runner(busy):
    server = busy(0.5)
    workspaces = [uuid.uuid4().hex for _ in range(5)]  # 5 x 4 = 20 the workspaces would allow
    results = speak_all([seat(server, uuid.uuid4().hex, w) for w in workspaces for _ in range(4)])
    assert [r.success for r in results] == [True] * 20
    assert server.most == a2a.RUNNER_CALLS == 16
