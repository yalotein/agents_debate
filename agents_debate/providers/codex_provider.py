"""Codex CLI provider.

Each debate speech would be a fresh, non-interactive ``codex exec`` invocation using the local
Codex CLI login. The CLI runs in a read-only sandbox because debate prompts can contain
untrusted user and agent text, and that sandbox blocks writes, not reads or the shell: a Codex
debater may run only where ``AD_ENABLE_CODEX=1`` is set and a Codex read canary printed REFUSED
on the host (D6, E13, ruling F35). The canary is ``runner/canary.py``'s (``codex_read_canary``,
wave L row L.5) and the gate here asks it, as the runner does before it offers the kind; the
service takes the seat while a runner that passed it is live (ruling F98), and ``call_agent``
starts no child before the gate lets one through. A CLI that is not logged in cannot conclude,
so the kind stays off until the owner logs it in (owner row 0.4).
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
    TIMEOUT_ERROR,
    CliProcess,
    child_environment,
)

_CODEX_DISABLED = (
    "Codex debaters are off: its read-only sandbox can still read the disk. Set AD_ENABLE_CODEX=1,"
    " and the kind runs only where the Codex read canary prints REFUSED (ruling F35)"
)


def codex_enabled() -> bool:
    return os.environ.get("AD_ENABLE_CODEX", "").strip() == "1"


def codex_read_canary_refused(codex_path: str = "codex") -> bool:
    """Whether a Codex read canary printed REFUSED on this host for ``codex_path`` (E13, ruling
    F35). The check and its kept verdict are ``runner/canary.py``'s, as the runner's and the
    in-process engine's are Claude's: REFUSED is kept for the process and any other verdict is
    asked again, so a CLI that was not logged in is asked again once it is."""
    from ..runner.canary import REFUSED, read_codex_canary

    return read_codex_canary(codex_path)[0] == REFUSED


def codex_off(codex_path: str = "codex") -> Optional[str]:
    """Why no Codex debater runs here, or None when one may: the switch, then the canary."""
    if not codex_enabled():
        return _CODEX_DISABLED
    if not codex_read_canary_refused(codex_path):
        return tr("cli.runner.codex_off", "en", prog="codex")  # the runner's own refusal
    return None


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
        self._process = CliProcess("codex", "Codex CLI")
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
        self._process.stop()

    def cleanup(self) -> None:
        self.stop()
        if self._scratch_dir is not None:
            shutil.rmtree(self._scratch_dir, ignore_errors=True)
            self._scratch_dir = None

    def readiness(self) -> tuple[bool, str]:
        """Why no Codex debater may run here (the switch, then the read canary: ruling F35),
        else the CLI's installation and local login, without returning account data."""
        if reason := codex_off(self.codex_path):
            return False, reason
        if "codex" in READY_KINDS:
            return True, "ready"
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
                env=child_environment("codex"),
            )
            if version.returncode != 0:
                return False, "Codex CLI version check failed; update or reinstall it"
            auth = subprocess.run(
                [resolved, "login", "status"],
                capture_output=True,
                text=True,
                timeout=10,
                env=child_environment("codex"),
            )
            if auth.returncode != 0:
                return False, "Codex CLI is not logged in"
            READY_KINDS.add("codex")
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
        if reason := codex_off(
            self.codex_path
        ):  # no child starts before the gate lets one through (F35)
            return self._failure(reason, start)
        return self._call_cli(instruction, system_prompt, work_dir, start)

    def _call_cli(
        self,
        instruction: str,
        system_prompt: Optional[str],
        work_dir: Optional[str],
        start: datetime,
    ) -> AgentResult:
        """One CLI call with no gate: the path ``call_agent`` takes once its gate is open, and the
        one the read canary starts the CLI through (``runner/canary.py``), so neither has a
        command line, a sandbox or a working folder of its own."""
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
            self._process.begin_call()
            stdout, error = self._process.run(cmd, prompt, scratch, self.timeout)
            if error is not None:
                # As the Claude provider: a call that ran out of its time is AGENT_TIMEOUT (ADENG-7).
                return self._failure(
                    "AGENT_TIMEOUT" if error.startswith(TIMEOUT_ERROR) else error, start
                )
            try:
                events = [json.loads(line) for line in (stdout or "").splitlines() if line.strip()]
            except json.JSONDecodeError:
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
