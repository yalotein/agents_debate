"""Claude Code Provider

Call Claude Code Agent through CLI.
"""

import json
import os
import signal
import subprocess
import tempfile
from datetime import datetime
from typing import List, Optional

from agents_debate.providers.base import AgentProvider, AgentResult


class ClaudeCodeProvider(AgentProvider):
    """Claude Code Agent Provider

    Call Claude Code Agent through Claude CLI.
    """

    #: Tools a debater never needs. Debate text is untrusted input (Feishu
    #: group members, GUI interrupts, other agents), and it reaches this CLI
    #: session, so shell and file writes are denied unless a caller opts in.
    DEFAULT_DISALLOWED_TOOLS = ["Bash", "Write", "Edit", "Task"]

    def __init__(
        self,
        claude_path: str = "claude",
        model: Optional[str] = None,
        timeout: int = 300,
        allowed_tools: Optional[List[str]] = None,
        disallowed_tools: Optional[List[str]] = None,
        permission_mode: str = "auto",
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
        self.allowed_tools = allowed_tools
        self.disallowed_tools = (
            list(self.DEFAULT_DISALLOWED_TOOLS) if disallowed_tools is None else disallowed_tools
        )
        self.permission_mode = permission_mode
        # Handle to the in-flight claude subprocess (Popen) so stop() can
        # kill a running speech immediately instead of waiting for timeout
        self._current_proc = None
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
        proc = self._current_proc
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                try:
                    proc.kill()
                except Exception:
                    pass

    def get_name(self) -> str:
        return "Claude Code"

    def is_available(self) -> bool:
        """Check if Claude CLI is available"""
        try:
            result = subprocess.run([self.claude_path, "--version"], capture_output=True, timeout=5)
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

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

            # Add model option
            if self.model:
                cmd.extend(["--model", self.model])

            # Add allowed tools if specified
            if self.allowed_tools:
                cmd.extend(["--allowedTools", ",".join(self.allowed_tools)])

            # Add denied tools if specified (e.g. disable web research)
            if self.disallowed_tools:
                cmd.extend(["--disallowedTools", ",".join(self.disallowed_tools)])

            # Add system prompt
            if system_prompt:
                cmd.extend(["--append-system-prompt", system_prompt])

            # Add working directory
            if work_dir:
                cmd.extend(["--add-dir", work_dir])

            # Execute command (Popen so stop() can kill an in-flight speech).
            # start_new_session puts the CLI and its children in their own
            # process group: killing the whole group closes the stdout pipe
            # immediately, whereas killing only the parent leaves orphaned
            # children holding the pipe and communicate() blocks until they
            # exit — the interrupt would appear to "do nothing".
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=self._work_dir(work_dir),
                start_new_session=True,
            )
            self._current_proc = proc
            try:
                stdout, stderr = proc.communicate(input=instruction, timeout=self.timeout)
            except subprocess.TimeoutExpired:
                self.stop()
                self._current_proc = None
                return AgentResult(
                    success=False,
                    result="",
                    trajectory=[],
                    metadata={},
                    error=f"Execution timeout (exceeded {self.timeout} seconds)",
                )
            finally:
                if self._current_proc is proc:
                    self._current_proc = None

            # Parse output
            return self._parse_output(stdout, start_time)

        except subprocess.TimeoutExpired:
            return AgentResult(
                success=False,
                result="",
                trajectory=[],
                metadata={},
                error=f"Execution timeout (exceeded {self.timeout} seconds)",
            )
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
                    # Final result
                    final_result = data.get("result", "")
                    num_turns = data.get("num_turns", 0)
                    duration_ms = data.get("duration_ms", 0)
                    cost_usd = data.get("total_cost_usd", 0.0)

            except json.JSONDecodeError:
                # Skip invalid JSON lines
                continue

        # Calculate actual elapsed time
        end_time = datetime.now()
        actual_duration_ms = int((end_time - start_time).total_seconds() * 1000)

        return AgentResult(
            success=bool(final_result),
            result=final_result,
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

    def call_agent_streaming(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ) -> AgentResult:
        """Call Claude Code Agent (streaming output)

        Use stream-json format to get complete trajectory.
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

            # Add allowed tools if specified
            if self.allowed_tools:
                cmd.extend(["--allowedTools", ",".join(self.allowed_tools)])

            # Add denied tools if specified (e.g. disable web research)
            if self.disallowed_tools:
                cmd.extend(["--disallowedTools", ",".join(self.disallowed_tools)])

            if system_prompt:
                cmd.extend(["--append-system-prompt", system_prompt])

            if work_dir:
                cmd.extend(["--add-dir", work_dir])

            # Execute command
            result = subprocess.run(
                cmd,
                input=instruction,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=self._work_dir(work_dir),
            )

            return self._parse_streaming_output(result.stdout, start_time)

        except subprocess.TimeoutExpired:
            return AgentResult(
                success=False, result="", trajectory=[], metadata={}, error="Execution timeout"
            )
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

        return AgentResult(
            success=bool(final_result),
            result=final_result,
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
        )
