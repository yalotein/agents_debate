"""``serve`` asked to stop always stops what it started (I-075).

A reader of an event stream keeps its connection open for as long as the room is open, and a
server that waits for every connection to close before it shuts down never stops: so ``serve``
bounds that wait (``http.GRACEFUL_SHUTDOWN_S``), then returns, and the runner it started is
stopped after it. The case runs the real ``serve`` in a process of its own, with a stand-in for
the app and for the runner child, sends it a real SIGTERM and reads what it did.
"""

from __future__ import annotations

import httpx
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from agents_debate.faces import http

ROOT = Path(__file__).resolve().parents[1]

#: ``serve --with-runner`` in a process of its own: a stand-in app whose event stream holds its
#: connection, as a live room's does, and a stand-in runner child that says when it is stopped.
#: ``argv[1]`` is the port and ``argv[2]`` the graceful-shutdown timeout of this run.
CHILD = """
import asyncio, sys
from fastapi import FastAPI
from agents_debate.faces import cli, http
from agents_debate.faces.stream import EventStream

port, http.GRACEFUL_SHUTDOWN_S = int(sys.argv[1]), float(sys.argv[2])


async def held():
    yield b"event: ping\\ndata: {}\\n\\n"
    await asyncio.sleep(3600)


app = FastAPI()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ad/v1/w/{ws}/debates/{debate_id}/events/stream")
def stream():
    return EventStream(held(), None)


class Runner:
    def terminate(self):
        print("RUNNER TERMINATED", flush=True)

    def wait(self, timeout=None):
        return 0


http.create_app = lambda *args, **kwargs: app
http.preflight = lambda lang: 0
cli.subprocess.Popen = lambda *args, **kwargs: Runner()
serve = cli.build_parser("en").parse_args(["serve", "--with-runner", "--port", str(port)])
sys.exit(cli._serve(serve, "en"))
"""


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _until(what, seconds: float = 30.0, say: str = "") -> None:
    deadline = time.monotonic() + seconds
    while not what():
        if time.monotonic() > deadline:
            raise AssertionError(f"serve did not answer: {say}")
        time.sleep(0.1)


def _serving(base: str) -> bool:
    try:
        return httpx.get(f"{base}/health", timeout=2).status_code == 200
    except httpx.TransportError:
        return False


def test_a_stream_reader_cannot_hold_serve_open_past_the_graceful_timeout(tmp_path):
    grace, log = 1.0, tmp_path / "serve.log"
    port = _free_port()
    with log.open("wb") as out:
        child = subprocess.Popen(
            [sys.executable, "-c", CHILD, str(port), str(grace)],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
        )  # fmt: skip
        try:
            base = f"http://127.0.0.1:{port}"
            _until(lambda: _serving(base), say=log.read_text()[-2000:])
            with httpx.Client(timeout=None) as client:
                with client.stream("GET", f"{base}/ad/v1/w/ws/debates/d/events/stream") as stream:
                    frames = stream.iter_bytes()  # kept: a reader that lets go of it disconnects
                    assert b"ping" in next(frames)  # the reader is connected, and holds the stream
                    asked = time.monotonic()
                    child.terminate()  # SIGTERM, as a service manager sends
                    code = child.wait(timeout=20)
            stopped = time.monotonic() - asked
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)

    assert code == 128 + signal.SIGTERM
    assert stopped < 10, f"serve took {stopped:.1f} s to stop with a reader connected"
    lines = log.read_text().splitlines()
    cut = next(i for i, line in enumerate(lines) if "timeout graceful shutdown exceeded" in line)
    assert next(i for i, line in enumerate(lines) if "RUNNER TERMINATED" in line) > cut


def test_the_wait_ends_before_docker_stops_waiting():
    """The compose file gives the API container no ``stop_grace_period``, so docker sends it
    SIGKILL 10 s after SIGTERM: the wait must have ended, and the process exited, before that."""
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")

    assert "stop_grace_period" not in compose.split("  agents-debate-runner:")[0]
    assert http.GRACEFUL_SHUTDOWN_S < 10
