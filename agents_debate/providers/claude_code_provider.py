"""Claude Code Provider

Call Claude Code Agent through CLI.
"""

import json
import logging
import os
import shutil
import signal
import subprocess
import threading
import tempfile
import time
from datetime import datetime
from typing import List, Optional

from agents_debate.providers.base import AgentProvider, AgentResult

logger = logging.getLogger(__name__)

_MAX_CLAUDE_OUTPUT_BYTES = 8 * 1024 * 1024
_MAX_CLAUDE_TIMEOUT_RETRIES = 1
_CLAUDE_RETRY_BACKOFF_SECONDS = 0.25


def _claude_retry_backoff(attempt: int) -> None:
    time.sleep(_CLAUDE_RETRY_BACKOFF_SECONDS * (2**attempt))


_CLAUDE_CHILD_ENV = {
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
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "NODE_EXTRA_CA_CERTS",
    "SSL_CERT_FILE",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
    "CLAUDE_CODE_OAUTH_TOKEN",
    "CLAUDE_CONFIG_DIR",
}


def _claude_child_environment() -> dict[str, str]:
    """Build a minimal environment for the Claude CLI child process.

    In particular, do not inherit unrelated model-provider, database, or
    deployment credentials from the hosting application.
    """
    allowed = {name.upper() for name in _CLAUDE_CHILD_ENV}
    return {name: value for name, value in os.environ.items() if name.upper() in allowed}


class ClaudeCodeProvider(AgentProvider):
    """Claude Code Agent Provider

    Call Claude Code Agent through Claude CLI.
    """

    #: Debate text is untrusted input (Feishu group members, GUI interrupts,
    #: other agents). The sandbox is an allow list (see ``_tool_policy_args``);
    #: this deny list is the second lock. WebSearch is controlled by ``web_search``.
    DEFAULT_DISALLOWED_TOOLS = [
        "Bash",
        "Read",
        "Grep",
        "Glob",
        "Write",
        "Edit",
        "NotebookEdit",
        "Task",
        "WebFetch",
        "Skill",
    ]

    def __init__(
        self,
        claude_path: str = "claude",
        model: Optional[str] = None,
        timeout: int = 300,
        allowed_tools: Optional[List[str]] = None,
        disallowed_tools: Optional[List[str]] = None,
        permission_mode: str = "auto",
        web_search: bool = True,
    ):
        """Initialize Claude Code Provider

        Args:
            claude_path: claude CLI path (default "claude")
            model: Model name (optional, e.g., "opus", "sonnet")
            timeout: Timeout (seconds)
            allowed_tools: List of tool names to allow (e.g., ["WebSearch", "WebFetch"])
            disallowed_tools: Tools to deny. Defaults to
                DEFAULT_DISALLOWED_TOOLS; pass an explicit list (``[]`` to
                deny nothing) to override.
            permission_mode: Permission mode ("auto", "bypassPermissions", "manual")
        """
        self.claude_path = claude_path
        self.model = model
        self.timeout = timeout
        # Online research is available by default. The provider-neutral
        # `web_search` option can turn it off; a legacy explicit tool allow-list
        # takes precedence when supplied.
        search_requested = web_search if allowed_tools is None else "WebSearch" in allowed_tools
        self.allowed_tools = ["WebSearch"] if search_requested else []
        if allowed_tools is not None:
            self.allowed_tools = list(allowed_tools)
        if disallowed_tools is None:
            self.disallowed_tools = list(self.DEFAULT_DISALLOWED_TOOLS)
            if not search_requested:
                self.disallowed_tools.append("WebSearch")
        else:
            self.disallowed_tools = list(disallowed_tools)
        self.permission_mode = permission_mode
        # Handle to the in-flight claude subprocess (Popen) so stop() can
        # kill a running speech immediately instead of waiting for timeout
        self._current_proc: Optional[subprocess.Popen[bytes]] = None
        # Set by an external stop() during a call: no new attempt may start.
        self._stop_requested = threading.Event()
        # Scratch cwd for speeches. Running in the server's checkout gave the
        # agent the repository as its working directory; a debater needs none.
        self._scratch_dir: Optional[str] = None

    def _work_dir(self, work_dir: Optional[str]) -> str:
        """Resolve the cwd for a speech, creating a scratch dir on first use."""
        if work_dir:
            return work_dir
        if self._scratch_dir is None:
            self._scratch_dir = tempfile.mkdtemp(prefix="agents_debate_")
        return self._scratch_dir

    def stop(self):
        """Kill the in-flight claude subprocess tree, if any.

        Called by the GUI on stop/interrupt so the debate reacts immediately
        instead of after the current speech finishes. Kills the whole process
        group (the CLI spawns children that inherit the stdout pipe; killing
        only the parent would leave communicate() blocked on those orphans).
        """
        self._stop_requested.set()
        self._kill_current()

    def _kill_current(self) -> None:
        proc = self._current_proc
        if proc is not None:
            try:
                # start_new_session makes the child PID its process-group ID.
                # Kill the group even if the direct child exited while a
                # descendant still holds one of its pipes open.
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                if proc.poll() is None:
                    try:
                        proc.kill()
                    except Exception:
                        pass

    def cleanup(self):
        """Stop any in-flight call and remove the scratch directory.

        Without this, every debate leaked an empty agents_debate_* dir in
        the system temp dir (review 2026-10-04 H-31).
        """
        self.stop()
        if self._scratch_dir is not None:
            shutil.rmtree(self._scratch_dir, ignore_errors=True)
            self._scratch_dir = None

    def get_name(self) -> str:
        return "Claude Code"

    def readiness(self) -> "tuple[bool, str]":
        """Check binary, version command, and authenticated CLI state.

        Output from ``claude auth status`` is deliberately never included in
        the returned reason because it can contain machine/account metadata.
        """
        resolved = shutil.which(self.claude_path)
        if resolved is None:
            candidate = os.path.expanduser(self.claude_path)
            if os.path.isfile(candidate) and not os.access(candidate, os.X_OK):
                return False, "Claude Code CLI is not executable; check its file permissions"
            return False, "Claude Code CLI was not found on PATH"
        try:
            version = subprocess.run(
                [resolved, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                env=_claude_child_environment(),
            )
            if version.returncode != 0:
                return False, "Claude Code CLI version check failed; update or reinstall it"

            auth = subprocess.run(
                [resolved, "auth", "status"],
                capture_output=True,
                text=True,
                timeout=10,
                env=_claude_child_environment(),
            )
            if auth.returncode != 0:
                return False, "Claude Code CLI is not logged in"
            try:
                status = json.loads(auth.stdout)
            except json.JSONDecodeError:
                return False, "Claude Code CLI returned an unreadable authentication status"
            if status.get("loggedIn") is not True:
                return False, "Claude Code CLI is not logged in"
            return True, "ready"
        except FileNotFoundError:
            return False, "Claude Code CLI disappeared during preflight"
        except subprocess.TimeoutExpired:
            return False, "Claude Code CLI preflight timed out"

    def is_available(self) -> bool:
        """Return whether the CLI is installed, responsive, and logged in."""
        ready, _ = self.readiness()
        return ready

    def _run_cli(
        self, cmd: List[str], instruction: str, work_dir: Optional[str]
    ) -> "tuple[Optional[str], Optional[str]]":
        """Run the CLI as its own session so stop() can kill the tree.

        Returns (stdout, None) on completion, or (None, error) when the
        timeout fired (the process group is killed first, so orphaned
        children cannot hold the stdout pipe open).
        """
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self._work_dir(work_dir),
            start_new_session=True,
            env=_claude_child_environment(),
        )
        self._current_proc = proc
        if self._stop_requested.is_set():
            self._kill_current()  # stop() landed before the handle was published
        stdout_buffer = bytearray()
        output_limit_exceeded = threading.Event()

        def drain_stdout() -> None:
            assert proc.stdout is not None
            while True:
                chunk = proc.stdout.read(64 * 1024)
                if not chunk:
                    return
                if len(stdout_buffer) + len(chunk) > _MAX_CLAUDE_OUTPUT_BYTES:
                    output_limit_exceeded.set()
                    return
                stdout_buffer.extend(chunk)

        stderr_tail = bytearray()

        def drain_stderr() -> None:
            # Keep the last 2 KB only; it is logged at DEBUG when the CLI fails.
            stream = proc.stderr
            assert stream is not None
            for chunk in iter(lambda: stream.read(4096), b""):
                stderr_tail.extend(chunk)
                del stderr_tail[:-2048]

        def send_instruction() -> None:
            assert proc.stdin is not None
            try:
                proc.stdin.write(instruction.encode("utf-8"))
                proc.stdin.flush()
            except (BrokenPipeError, OSError):
                pass
            finally:
                try:
                    proc.stdin.close()
                except OSError:
                    pass

        stdout_reader = threading.Thread(target=drain_stdout, daemon=True)
        stdin_writer = threading.Thread(target=send_instruction, daemon=True)
        stderr_reader = threading.Thread(target=drain_stderr, daemon=True)
        stdout_reader.start()
        stderr_reader.start()
        stdin_writer.start()
        deadline = time.monotonic() + self.timeout
        try:
            while True:
                if output_limit_exceeded.is_set():
                    self._kill_current()
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=2)
                    stdout_reader.join(timeout=1)
                    return None, (
                        "Claude Code CLI output exceeded the "
                        f"{_MAX_CLAUDE_OUTPUT_BYTES}-byte limit"
                    )
                if time.monotonic() >= deadline:
                    self._kill_current()
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=2)
                    stdout_reader.join(timeout=1)
                    return None, f"Execution timeout (exceeded {self.timeout} seconds)"
                if proc.poll() is not None and not stdout_reader.is_alive():
                    break
                time.sleep(0.01)

            stdout_reader.join(timeout=1)
            stdin_writer.join(timeout=1)
            # The child can exit in the same scheduling window that the
            # reader detects an oversized final chunk. The main loop may
            # observe `proc.poll()` and a stopped reader before re-checking
            # the event, so re-check after joining to preserve the bounded
            # output failure instead of parsing an empty/truncated success.
            if output_limit_exceeded.is_set():
                self._kill_current()
                return None, (
                    "Claude Code CLI output exceeded the " f"{_MAX_CLAUDE_OUTPUT_BYTES}-byte limit"
                )
            stdout = bytes(stdout_buffer).decode("utf-8")
            if proc.returncode != 0:
                stderr_reader.join(timeout=1)
                logger.debug(
                    "Claude Code CLI stderr tail: %s", bytes(stderr_tail).decode(errors="replace")
                )
                return None, f"Claude Code CLI exited with status {proc.returncode}"
            return stdout, None
        except UnicodeDecodeError:
            return None, "Claude Code CLI output was not valid UTF-8"
        finally:
            if self._current_proc is proc:
                self._current_proc = None

    def _run_cli_with_retry(
        self, cmd: List[str], instruction: str, work_dir: Optional[str]
    ) -> "tuple[Optional[str], Optional[str]]":
        """Retry a timed-out CLI invocation once with bounded backoff.

        Only an explicit execution timeout is retried. The failed attempt's
        partial stdout is discarded by ``_run_cli``; callers receive only one
        completed response, so the debate node can submit at most one speech.
        A timeout may still have consumed provider tokens before termination.
        A stop() during the call ends it without a retry.
        """
        self._stop_requested.clear()
        for attempt in range(_MAX_CLAUDE_TIMEOUT_RETRIES + 1):
            stdout, error = self._run_cli(cmd, instruction, work_dir)
            if error is None or not error.startswith("Execution timeout"):
                return stdout, error
            if attempt == _MAX_CLAUDE_TIMEOUT_RETRIES or self._stop_requested.is_set():
                return None, error
            _claude_retry_backoff(attempt)
        raise AssertionError("unreachable")

    def call_agent(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ) -> AgentResult:
        """Call Claude Code Agent

        Args:
            instruction: User instruction
            system_prompt: System prompt (for setting persona)
            work_dir: Working directory

        Returns:
            AgentResult containing result and trajectory
        """
        start_time = datetime.now()

        try:
            # Build command
            cmd = [
                self.claude_path,
                "-p",  # Non-interactive mode
                "--output-format",
                "json",  # JSON output
                "--permission-mode",
                self.permission_mode,  # Permission mode
            ]

            if self.model:
                cmd.extend(["--model", self.model])

            cmd.extend(self._tool_policy_args())

            if system_prompt:
                cmd.extend(["--append-system-prompt", system_prompt])

            if work_dir:
                cmd.extend(["--add-dir", work_dir])

            # Popen + own session: the GUI's stop button must be able to
            # kill an in-flight speech immediately (see _run_cli).
            stdout, error = self._run_cli_with_retry(cmd, instruction, work_dir)
            if error is not None:
                return AgentResult(
                    success=False, result="", trajectory=[], metadata={}, error=error
                )

            # Parse output
            return self._parse_output(stdout or "", start_time)

        except Exception as e:
            return AgentResult(
                success=False, result="", trajectory=[], metadata={}, error=f"Call failed: {e!s}"
            )

    def _parse_output(self, output: str, start_time: datetime) -> AgentResult:
        """Parse Claude output

        Claude's stream-json output is multi-line JSON, needs line-by-line parsing.
        """
        trajectory = []
        final_result = ""
        session_id = None
        num_turns = 0
        duration_ms = 0
        cost_usd = 0.0

        for line in output.strip().split("\n"):
            if not line:
                continue

            try:
                data = json.loads(line)
                trajectory.append(data)

                # Extract key information
                msg_type = data.get("type")

                if msg_type == "system" and data.get("subtype") == "init":
                    session_id = data.get("session_id")

                elif msg_type == "result":
                    if data.get("is_error"):
                        # An error envelope's `result` is an error text, not a speech.
                        subtype = str(data.get("subtype", "unknown"))[:64]
                        return AgentResult(
                            success=False,
                            result="",
                            trajectory=trajectory,
                            metadata={"provider": "claude_code"},
                            error=f"Claude Code CLI reported an error ({subtype})",
                        )
                    # Final result
                    final_result = data.get("result", "")
                    # `--output-format json` returns one result envelope with
                    # the session ID at the top level (unlike stream-json,
                    # which emits a separate system/init event).
                    session_id = data.get("session_id", session_id)
                    num_turns = data.get("num_turns", 0)
                    duration_ms = data.get("duration_ms", 0)
                    cost_usd = data.get("total_cost_usd", 0.0)

            except json.JSONDecodeError:
                # Skip invalid JSON lines
                continue

        # Calculate actual elapsed time
        end_time = datetime.now()
        actual_duration_ms = int((end_time - start_time).total_seconds() * 1000)
        valid_result = isinstance(final_result, str) and bool(final_result.strip())

        return AgentResult(
            success=valid_result,
            result=final_result if valid_result else "",
            trajectory=trajectory,
            metadata={
                "provider": "claude_code",
                "session_id": session_id,
                "output_lines": len(trajectory),
            },
            duration_ms=duration_ms or actual_duration_ms,
            num_turns=num_turns,
            cost_usd=cost_usd,
            session_id=session_id,
            error=None if valid_result else "Claude Code CLI returned no valid final result",
        )

    def get_available_tools(self) -> List[str]:
        """Get available tools for Claude Code"""
        # These are tools available by default in Claude Code
        return [
            "Bash",  # Execute commands
            "Read",  # Read files
            "Write",  # Write files
            "Edit",  # Edit files
            "WebSearch",  # Web search
            "WebFetch",  # Fetch web pages
            "Task",  # Task management
            "Skill",  # Skill invocation
            # ... more tools
        ]

    def _tool_policy_args(self) -> List[str]:
        """Allow-list sandbox: WebSearch or no built-in tool at all.

        ``--tools`` limits the built-in tools to the named ones, and
        ``--strict-mcp-config`` plus ``--setting-sources ""`` keep the
        operator's MCP servers, settings, hooks and permission rules out of the
        debater. A block list alone let a debater read files outside its
        scratch folder with Grep (measured, plan fact R10).
        """
        args = [
            "--tools",
            "WebSearch" if self.supports_web_research() else "",
            "--strict-mcp-config",
            "--setting-sources",
            "",
        ]
        if self.allowed_tools:
            args.extend(["--allowedTools", ",".join(self.allowed_tools)])
        if self.disallowed_tools:
            args.extend(["--disallowedTools", ",".join(self.disallowed_tools)])
        return args

    def supports_web_research(self) -> bool:
        """Return whether WebSearch is enabled by this instance's tool policy."""
        if "WebSearch" in self.disallowed_tools:
            return False
        if self.allowed_tools is not None:
            return "WebSearch" in self.allowed_tools
        return True

    def call_agent_streaming(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ) -> AgentResult:
        """Call Claude Code Agent (streaming output)

        Use stream-json format to get complete trajectory. Runs through the
        same Popen/own-session path as call_agent so stop() can interrupt it.
        """
        start_time = datetime.now()

        try:
            # Build command (using stream-json)
            cmd = [
                self.claude_path,
                "-p",
                "--output-format",
                "stream-json",  # Streaming JSON
                "--verbose",
                "--permission-mode",
                self.permission_mode,  # Permission mode
            ]

            if self.model:
                cmd.extend(["--model", self.model])

            cmd.extend(self._tool_policy_args())

            if system_prompt:
                cmd.extend(["--append-system-prompt", system_prompt])

            if work_dir:
                cmd.extend(["--add-dir", work_dir])

            stdout, error = self._run_cli_with_retry(cmd, instruction, work_dir)
            if error is not None:
                return AgentResult(
                    success=False, result="", trajectory=[], metadata={}, error=error
                )

            return self._parse_streaming_output(stdout or "", start_time)

        except Exception as e:
            return AgentResult(
                success=False, result="", trajectory=[], metadata={}, error=f"Call failed: {e!s}"
            )

    def _parse_streaming_output(self, output: str, start_time: datetime) -> AgentResult:
        """Parse streaming output

        stream-json format contains complete execution trajectory:
        - thinking: Thought process
        - tool_use: Tool calls
        - tool_result: Tool results
        - text: Text output
        - result: Final result
        """
        trajectory = []
        final_result = ""
        session_id = None
        num_turns = 0
        duration_ms = 0
        cost_usd = 0.0

        for line in output.strip().split("\n"):
            if not line:
                continue

            try:
                data = json.loads(line)
                trajectory.append(data)

                msg_type = data.get("type")

                if msg_type == "system" and data.get("subtype") == "init":
                    session_id = data.get("session_id")

                elif msg_type == "result":
                    final_result = data.get("result", "")
                    num_turns = data.get("num_turns", 0)
                    duration_ms = data.get("duration_ms", 0)
                    cost_usd = data.get("total_cost_usd", 0.0)

            except json.JSONDecodeError:
                continue

        end_time = datetime.now()
        actual_duration_ms = int((end_time - start_time).total_seconds() * 1000)
        valid_result = isinstance(final_result, str) and bool(final_result.strip())

        return AgentResult(
            success=valid_result,
            result=final_result if valid_result else "",
            trajectory=trajectory,
            metadata={
                "provider": "claude_code",
                "session_id": session_id,
                "output_lines": len(trajectory),
            },
            duration_ms=duration_ms or actual_duration_ms,
            num_turns=num_turns,
            cost_usd=cost_usd,
            session_id=session_id,
            error=None if valid_result else "Claude Code CLI returned no valid final result",
        )
