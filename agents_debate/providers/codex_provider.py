"""Codex CLI provider.

Each debate speech is a fresh, non-interactive ``codex exec`` invocation using
the local Codex CLI login. The CLI runs in a read-only sandbox because debate
prompts can contain untrusted user and agent text. That sandbox blocks writes,
not reads or the shell, so Codex seats stay off unless ``AD_ENABLE_CODEX=1``.
"""

import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from typing import List, Optional

from agents_debate.providers.base import AgentProvider, AgentResult

_MAX_CODEX_OUTPUT_BYTES = 8 * 1024 * 1024

_CODEX_CHILD_ENV = {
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
    "CODEX_HOME",
    "OPENAI_API_KEY",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "NODE_EXTRA_CA_CERTS",
    "SSL_CERT_FILE",
}

_CODEX_DISABLED = (
    "Codex debaters are off: its read-only sandbox can still read the disk. "
    "Set AD_ENABLE_CODEX=1 only on a runner where the read canary is refused"
)


def codex_enabled() -> bool:
    return os.environ.get("AD_ENABLE_CODEX", "").strip() == "1"


def _codex_child_environment() -> dict[str, str]:
    """Pass only CLI runtime/auth settings, not unrelated app credentials."""
    allowed = {name.upper() for name in _CODEX_CHILD_ENV}
    return {name: value for name, value in os.environ.items() if name.upper() in allowed}


class CodexProvider(AgentProvider):
    """Run debate turns through the installed and authenticated Codex CLI."""

    def __init__(
        self,
        codex_path: str = "codex",
        model: Optional[str] = None,
        timeout: int = 300,
        sandbox: str = "read-only",
        web_search: bool = True,
    ):
        if sandbox != "read-only":
            raise ValueError("Codex debate provider only supports the read-only sandbox")
        self.codex_path = codex_path
        self.model = model
        self.timeout = timeout
        self.sandbox = sandbox
        self.web_search = bool(web_search)
        self._current_proc: Optional[subprocess.Popen[bytes]] = None
        self._scratch_dir: Optional[str] = None

    def get_name(self) -> str:
        return "Codex CLI"

    def _work_dir(self, work_dir: Optional[str]) -> str:
        if work_dir:
            return work_dir
        if self._scratch_dir is None:
            self._scratch_dir = tempfile.mkdtemp(prefix="agents_debate_codex_")
        return self._scratch_dir

    def stop(self) -> None:
        """Kill the CLI and its descendants so interrupt works immediately."""
        proc = self._current_proc
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                if proc.poll() is None:
                    try:
                        proc.kill()
                    except Exception:
                        pass

    def cleanup(self) -> None:
        self.stop()
        if self._scratch_dir is not None:
            shutil.rmtree(self._scratch_dir, ignore_errors=True)
            self._scratch_dir = None

    def readiness(self) -> tuple[bool, str]:
        """Check CLI installation and local login without returning account data."""
        if not codex_enabled():
            return False, _CODEX_DISABLED
        resolved = shutil.which(self.codex_path)
        if resolved is None:
            candidate = os.path.expanduser(self.codex_path)
            if os.path.isfile(candidate) and not os.access(candidate, os.X_OK):
                return False, "Codex CLI is not executable; check its file permissions"
            return False, "Codex CLI was not found on PATH"
        try:
            version = subprocess.run(
                [resolved, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                env=_codex_child_environment(),
            )
            if version.returncode != 0:
                return False, "Codex CLI version check failed; update or reinstall it"
            auth = subprocess.run(
                [resolved, "login", "status"],
                capture_output=True,
                text=True,
                timeout=10,
                env=_codex_child_environment(),
            )
            if auth.returncode != 0:
                return False, "Codex CLI is not logged in"
            return True, "ready"
        except FileNotFoundError:
            return False, "Codex CLI disappeared during preflight"
        except subprocess.TimeoutExpired:
            return False, "Codex CLI preflight timed out"

    def is_available(self) -> bool:
        return self.readiness()[0]

    def call_agent(
        self,
        instruction: str,
        system_prompt: Optional[str] = None,
        work_dir: Optional[str] = None,
    ) -> AgentResult:
        start = datetime.now()
        if not codex_enabled():
            return self._failure(_CODEX_DISABLED, start)
        scratch = self._work_dir(work_dir)
        output_path = os.path.join(
            scratch, f"codex-last-message-{os.getpid()}-{time.time_ns()}.txt"
        )
        prompt = (
            (f"SYSTEM INSTRUCTIONS:\n{system_prompt}\n\n") if system_prompt else ""
        ) + instruction
        cmd = [self.codex_path]
        if self.web_search:
            # `--search` is a top-level Codex CLI flag, before the `exec`
            # subcommand. It enables the native hosted web_search tool and
            # does not relax the model-generated shell sandbox.
            cmd.append("--search")
        else:
            # Codex otherwise keeps cached web search available by default.
            # Disable the tool itself when the user turns research off.
            cmd.extend(["--config", 'web_search="disabled"'])
        cmd.extend(
            [
                "exec",
                "--ignore-user-config",
                "--ephemeral",
                "--sandbox",
                self.sandbox,
                "--skip-git-repo-check",
                "-C",
                scratch,
                "--json",
                "--output-last-message",
                output_path,
            ]
        )
        if self.model:
            cmd.extend(["--model", self.model])

        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=scratch,
                start_new_session=True,
                env=_codex_child_environment(),
            )
            self._current_proc = proc
            output = bytearray()
            too_large = threading.Event()

            def drain() -> None:
                assert proc.stdout is not None
                while True:
                    chunk = proc.stdout.read(64 * 1024)
                    if not chunk:
                        return
                    if len(output) + len(chunk) > _MAX_CODEX_OUTPUT_BYTES:
                        too_large.set()
                        return
                    output.extend(chunk)

            def send_prompt() -> None:
                # On its own thread: a child that never reads stdin must not
                # block the caller past the deadline below.
                assert proc.stdin is not None
                try:
                    proc.stdin.write(prompt.encode("utf-8"))
                except OSError:
                    pass
                finally:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass

            reader = threading.Thread(target=drain, daemon=True)
            reader.start()
            threading.Thread(target=send_prompt, daemon=True).start()
            try:
                deadline = time.monotonic() + self.timeout
                while proc.poll() is None and reader.is_alive():
                    if too_large.is_set():
                        self.stop()
                        return self._failure("Codex CLI output exceeded the 8 MiB limit", start)
                    if time.monotonic() >= deadline:
                        self.stop()
                        return self._failure(
                            f"Execution timeout (exceeded {self.timeout} seconds)", start
                        )
                    time.sleep(0.01)
                proc.wait(timeout=2)
                reader.join(timeout=1)
            finally:
                if proc.poll() is None:
                    self.stop()
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                if self._current_proc is proc:
                    self._current_proc = None

            if too_large.is_set():
                return self._failure("Codex CLI output exceeded the 8 MiB limit", start)
            if proc.returncode != 0:
                return self._failure(f"Codex CLI exited with status {proc.returncode}", start)
            try:
                events = [
                    json.loads(line) for line in output.decode("utf-8").splitlines() if line.strip()
                ]
            except (UnicodeDecodeError, json.JSONDecodeError):
                return self._failure("Codex CLI returned unreadable JSONL output", start)

            final = ""
            session_id = None
            num_turns = 0
            for event in events:
                if event.get("type") == "thread.started":
                    session_id = event.get("thread_id")
                elif event.get("type") == "turn.completed":
                    num_turns += 1
            try:
                with open(output_path, encoding="utf-8") as last_message:
                    final = last_message.read().strip()
            except OSError:
                # Compatibility fallback for CLI versions that emit the final
                # assistant message in JSONL but do not create -o output.
                for event in reversed(events):
                    item = event.get("item", {})
                    if (
                        event.get("type") == "item.completed"
                        and item.get("type") == "agent_message"
                    ):
                        final = str(item.get("text", "")).strip()
                        if final:
                            break
            valid = bool(final)
            duration = int((datetime.now() - start).total_seconds() * 1000)
            return AgentResult(
                success=valid,
                result=final if valid else "",
                trajectory=events,
                metadata={
                    "provider": "codex",
                    "session_id": session_id,
                    "output_lines": len(events),
                },
                duration_ms=duration,
                num_turns=num_turns,
                session_id=session_id,
                error=None if valid else "Codex CLI returned no valid final result",
            )
        except Exception as exc:
            return self._failure(f"Codex CLI call failed: {exc!s}", start)
        finally:
            try:
                os.unlink(output_path)
            except OSError:
                pass

    @staticmethod
    def _failure(message: str, start: datetime) -> AgentResult:
        return AgentResult(
            success=False,
            result="",
            trajectory=[],
            metadata={"provider": "codex"},
            duration_ms=int((datetime.now() - start).total_seconds() * 1000),
            error=message,
        )

    def get_available_tools(self) -> List[str]:
        # Web search is an explicit hosted tool; local commands remain
        # constrained by Codex's read-only sandbox.
        return ["WebSearch"] if self.web_search else []

    def supports_web_research(self) -> bool:
        return self.web_search
