"""Claude Code Provider

Call Claude Code Agent through CLI.
"""

import json
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from typing import List, Optional

from agents_debate.i18n import tr
from agents_debate.providers.base import AgentProvider, AgentResult
from agents_debate.providers.process import (
    READY_KINDS,
    CliProcess,
    child_environment,
    cli_said,
)

_MAX_CLAUDE_TIMEOUT_RETRIES = 1
_CLAUDE_RETRY_BACKOFF_SECONDS = 0.25
_PROBE_TIMEOUT_SECONDS = 60
_LOGIN_HELP = (
    "export the Claude CLI's login variables in the shell that starts agents_debate, "
    "or set CLAUDE_CODE_OAUTH_TOKEN from `claude setup-token`"
)


def _claude_retry_backoff(attempt: int) -> None:
    time.sleep(_CLAUDE_RETRY_BACKOFF_SECONDS * (2**attempt))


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
        # The in-flight child, so stop() can kill a running speech at once.
        self._process = CliProcess("claude", "Claude Code CLI")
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
        """Kill the in-flight claude process tree, if any; no retry may start."""
        self._process.stop()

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
        """Check the binary, then prove one sandboxed call can log in.

        ``claude auth status`` reads the operator's settings, which a debater
        (``--setting-sources ""``) cannot, so the probe is a tiny ``claude -p``
        call with the speech flags. Its output is never put in the reason
        because it can contain account metadata.
        """
        if "claude" in READY_KINDS:
            return True, "ready"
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
                env=child_environment("claude"),
            )
            if version.returncode != 0:
                return False, "Claude Code CLI version check failed; update or reinstall it"

            probe = subprocess.run(
                [
                    resolved,
                    "-p",
                    "--output-format",
                    "json",
                    "--permission-mode",
                    self.permission_mode,
                    "--model",
                    self.model or "haiku",
                    "--tools",
                    "",
                    "--strict-mcp-config",
                    "--setting-sources",
                    "",
                ],
                input="ok",
                capture_output=True,
                text=True,
                timeout=_PROBE_TIMEOUT_SECONDS,
                cwd=self._work_dir(None),
                env=child_environment("claude"),
            )
        except FileNotFoundError:
            return False, "Claude Code CLI disappeared during preflight"
        except subprocess.TimeoutExpired:
            return False, "Claude Code CLI preflight timed out"
        try:
            envelope = json.loads(probe.stdout)
        except json.JSONDecodeError:
            envelope = None
        text = str(envelope.get("result", "")).lower() if isinstance(envelope, dict) else ""
        failed = (
            not isinstance(envelope, dict)
            or envelope.get("type") != "result"
            or bool(envelope.get("is_error"))
        )
        login_words = ("login", "auth", "api key", "token")
        if "not logged in" in text or (failed and any(word in text for word in login_words)):
            return False, tr("cli.runner.not_logged_in", "en")
        if failed:
            return False, f"Claude Code CLI test call failed; check the network, or {_LOGIN_HELP}"
        READY_KINDS.add("claude")
        return True, "ready"

    def is_available(self) -> bool:
        """Return whether the CLI is installed, responsive, and logged in."""
        ready, _ = self.readiness()
        return ready

    def _run_cli(
        self, cmd: List[str], instruction: str, work_dir: Optional[str]
    ) -> "tuple[Optional[str], Optional[str]]":
        """One CLI attempt through the shared child-process runner."""
        return self._process.run(cmd, instruction, self._work_dir(work_dir), self.timeout)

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
        self._process.begin_call()
        for attempt in range(_MAX_CLAUDE_TIMEOUT_RETRIES + 1):
            stdout, error = self._run_cli(cmd, instruction, work_dir)
            if error is None or not error.startswith("Execution timeout"):
                return stdout, error
            if attempt == _MAX_CLAUDE_TIMEOUT_RETRIES or self._process.stop_requested():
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
        """Parse Claude output (`json` or multi-line `stream-json`), line by line."""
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
                        said = data.get("result")
                        return AgentResult(
                            success=False,
                            result="",
                            trajectory=trajectory,
                            metadata={"provider": "claude_code"},
                            error=f"Claude Code CLI reported an error ({subtype})"
                            + (f"; it said {cli_said(said)}" if said else ""),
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

            # One parser for both formats, so an is_error envelope fails here too.
            return self._parse_output(stdout or "", start_time)

        except Exception as e:
            return AgentResult(
                success=False, result="", trajectory=[], metadata={}, error=f"Call failed: {e!s}"
            )
