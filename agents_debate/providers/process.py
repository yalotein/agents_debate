"""One child-process runner for every agent CLI provider (claude, codex).

A provider builds its command line and parses the output; this module owns the
rest: the child environment allow list, its own session so a stop can kill the
whole process tree, a writer thread (a child that never reads stdin cannot
block the caller), a deadline, an output cap and a bounded stderr tail.
"""

import json
import logging
import os
import signal
import subprocess
import threading
import time
import unicodedata
from typing import List, Optional

logger = logging.getLogger(__name__)

MAX_OUTPUT_BYTES = 8 * 1024 * 1024
#: How a call that ran out of its time is reported: the start of the error ``run`` returns.
TIMEOUT_ERROR = "Execution timeout"

# Design 50 section 3.4: a variable that tells a CLI where its own login lives
# may pass; a provider's model API key and every application secret may not
# (tests/test_cli_process.py names the refused ones).
_COMMON_CHILD_ENV = frozenset(
    {
        "PATH",
        "HOME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "TMP",
        "TEMP",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "XDG_CONFIG_HOME",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "NODE_EXTRA_CA_CERTS",
        "SSL_CERT_FILE",
    }
)
# Ruling F18: how the agent CLI itself logs in may pass to its child; a model API key never does.
CHILD_ENV = {
    "claude": _COMMON_CHILD_ENV
    | {
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "CLAUDE_CONFIG_DIR",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
    },
    "codex": _COMMON_CHILD_ENV | {"CODEX_HOME"},
}


#: Kinds whose readiness probe passed in this process; a debate probes once per kind.
#: A failure is not cached, so a fixed login is seen without a restart.
READY_KINDS: set[str] = set()
#: Set by the runner: how many CLI children may run at once across its debates (design 10).
CHILD_SLOTS: Optional[threading.Semaphore] = None


def child_environment(kind: str) -> dict[str, str]:
    """The environment a ``kind`` CLI child gets: the allow list, nothing else."""
    allowed = CHILD_ENV[kind]
    return {name: value for name, value in os.environ.items() if name.upper() in allowed}


#: What the spawn line shows of a command (I-072), word by word: ``None`` for a word that takes
#: no value (a flag, the Codex subcommand), ``True`` for a flag whose value is shown (the
#: provider's own words and a seat's settings), ``False`` for a flag whose value stays out (the
#: system prompt, a path). A word the table does not name is not shown, and neither is what
#: follows it, so a flag added later carries nothing to a log until the table names it.
_SPAWN_SHOWN: dict[str, Optional[bool]] = {
    "-p": None,
    "--verbose": None,
    "--strict-mcp-config": None,
    "--search": None,
    "exec": None,
    "--ignore-user-config": None,
    "--ephemeral": None,
    "--skip-git-repo-check": None,
    "--json": None,
    "--output-format": True,
    "--permission-mode": True,
    "--tools": True,
    "--setting-sources": True,
    "--allowedTools": True,
    "--disallowedTools": True,
    "--model": True,
    "--sandbox": True,
    "--config": True,
    "--append-system-prompt": False,
    "--add-dir": False,
    "-C": False,
    "--output-last-message": False,
}
_NOT_LOGGED = "<not logged>"


def spawn_line(cmd: List[str]) -> str:
    """The command a child is started with, as one JSON line for the log: the executable and the
    words ``_SPAWN_SHOWN`` names, with the value of each flag marked ``True``. Nothing else
    reaches a log (I-072): not the prompt after ``--append-system-prompt``, not a path, and the
    environment is not on the command line at all."""
    shown: List[str] = [cmd[0]]
    value: Optional[bool] = None  # set while the next word is the value of a table flag
    for word in cmd[1:]:
        if value is not None:
            shown.append(word if value else _NOT_LOGGED)
            value = None
        elif word in _SPAWN_SHOWN:
            shown.append(word)
            value = _SPAWN_SHOWN[word]
    return json.dumps(shown)


def cli_said(text: object) -> str:
    """The CLI's own words in an error: untrusted, so one quoted line of at most 300 characters."""
    flat = "".join(c for c in " ".join(str(text).split()) if unicodedata.category(c)[0] != "C")
    return json.dumps(flat[:300], ensure_ascii=False)


def _result_text(stdout: bytes) -> str:
    """The ``result`` text of the last result event on stdout (``json``/``stream-json``), or ""."""
    for line in reversed(stdout.decode(errors="replace").splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            return str(event.get("result") or "")
    return ""


def _failed_turn_text(stdout: bytes) -> str:
    """The message of the last failed turn or error event on stdout (the Codex CLI's own JSONL),
    or "": the words a failed call leaves where Claude leaves a result event."""
    for line in reversed(stdout.decode(errors="replace").splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") in ("turn.failed", "error"):
            error = event.get("error")
            return str(error.get("message") if isinstance(error, dict) else error or "")
    return ""


class CliProcess:
    """Runs one CLI call at a time for a provider and can stop it from any thread."""

    def __init__(self, kind: str, label: str):
        self.kind = kind
        self.label = label
        self.proc: Optional[subprocess.Popen[bytes]] = None
        self._stop_requested = threading.Event()
        # The runner's per-debate cancel: nothing here clears it, so a stop that lands
        # between a pre-check and begin_call() is never lost (NEW-022).
        self.cancel: Optional[threading.Event] = None

    def begin_call(self) -> None:
        """Forget a stop from an earlier call; call once per provider call."""
        self._stop_requested.clear()

    def stop_requested(self) -> bool:
        return self._stop_requested.is_set() or (self.cancel is not None and self.cancel.is_set())

    def stop(self) -> None:
        """Kill the running child's process group; no new run may start."""
        self._stop_requested.set()
        self._kill()

    def _kill(self) -> None:
        proc = self.proc
        if proc is None:
            return
        try:
            # start_new_session makes the child PID its process-group ID. Kill
            # the group even if the direct child exited while a descendant
            # still holds one of its pipes open.
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            if proc.poll() is None:
                try:
                    proc.kill()
                except OSError:
                    pass

    def run(
        self, cmd: List[str], stdin_text: str, cwd: str, timeout: float
    ) -> "tuple[Optional[str], Optional[str]]":
        """Return (stdout, None) on a clean exit, else (None, error)."""
        slots = CHILD_SLOTS
        if slots is None:
            return self._run(cmd, stdin_text, cwd, timeout)
        while not slots.acquire(timeout=0.5):
            if self.stop_requested():
                return None, f"{self.label} call stopped before it started"
        try:
            return self._run(cmd, stdin_text, cwd, timeout)
        finally:
            slots.release()

    def _run(
        self, cmd: List[str], stdin_text: str, cwd: str, timeout: float
    ) -> "tuple[Optional[str], Optional[str]]":
        if self.stop_requested():
            # stop() landed before this run (e.g. during a retry backoff).
            return None, f"{self.label} call stopped before it started"
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            start_new_session=True,
            env=child_environment(self.kind),
        )
        logger.info("%s spawned with %s", self.label, spawn_line(cmd))  # the run's spawn record
        self.proc = proc
        if self.stop_requested():
            self._kill()  # stop() landed before the handle was published
        stdout_buffer = bytearray()
        too_large = threading.Event()
        stderr_tail = bytearray()
        limit = MAX_OUTPUT_BYTES

        def drain_stdout() -> None:
            assert proc.stdout is not None
            while True:
                chunk = proc.stdout.read(64 * 1024)
                if not chunk:
                    return
                if len(stdout_buffer) + len(chunk) > limit:
                    too_large.set()
                    return
                stdout_buffer.extend(chunk)

        def drain_stderr() -> None:
            # Keep the last 2 KB only; it is logged at DEBUG when the CLI fails.
            stream = proc.stderr
            assert stream is not None
            for chunk in iter(lambda: stream.read(4096), b""):
                stderr_tail.extend(chunk)
                del stderr_tail[:-2048]

        def send_input() -> None:
            assert proc.stdin is not None
            try:
                proc.stdin.write(stdin_text.encode("utf-8"))
                proc.stdin.flush()
            except OSError:
                pass
            finally:
                try:
                    proc.stdin.close()
                except OSError:
                    pass

        stdout_reader = threading.Thread(target=drain_stdout, daemon=True)
        stderr_reader = threading.Thread(target=drain_stderr, daemon=True)
        stdin_writer = threading.Thread(target=send_input, daemon=True)
        for thread in (stdout_reader, stderr_reader, stdin_writer):
            thread.start()
        too_large_error = f"{self.label} output exceeded the {limit}-byte limit"
        deadline = time.monotonic() + timeout
        error: Optional[str] = None
        try:
            while error is None:
                if too_large.is_set():
                    error = too_large_error
                elif time.monotonic() >= deadline:
                    error = f"{TIMEOUT_ERROR} (exceeded {timeout} seconds)"
                elif self.cancel is not None and self.cancel.is_set():
                    error = f"{self.label} call stopped"  # the runner's stop: killed below
                elif proc.poll() is not None and not stdout_reader.is_alive():
                    break
                else:
                    time.sleep(0.01)
            stdout_reader.join(timeout=1)
            stdin_writer.join(timeout=1)
            # The child can exit in the same window that the reader sees an
            # oversized last chunk; re-check so it is never parsed as success.
            if error is None and too_large.is_set():
                error = too_large_error
            if error is not None:
                return None, error
            if proc.returncode != 0:
                stderr_reader.join(timeout=1)
                logger.debug(
                    "%s stderr tail: %s", self.label, bytes(stderr_tail).decode(errors="replace")
                )
                error = f"{self.label} exited with status {proc.returncode}"
                said = _result_text(bytes(stdout_buffer)) or _failed_turn_text(
                    bytes(stdout_buffer)
                )  # "Not logged in" comes here, not stderr
                return None, f"{error}; it said {cli_said(said)}" if said else error
            try:
                return bytes(stdout_buffer).decode("utf-8"), None
            except UnicodeDecodeError:
                return None, f"{self.label} output was not valid UTF-8"
        finally:
            if error is not None or proc.poll() is None:
                self._kill()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
            if self.proc is proc:
                self.proc = None
