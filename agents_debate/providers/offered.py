"""``OfferedProvider``: a seat whose speech comes from outside the runner (design 11 section 2).

Kinds ``connected`` (an agent CLI on its holder's machine, through ``agents-debate seat``) and
``human`` (a person, from any face). The runner binds :attr:`offer` to its driver: the turn is
marked ``offered`` on its row, and the call returns when the holder's ``turns.submit`` or
``turns.decline`` lands, or the deadline passes. It runs no process and holds no database
connection while it waits (E7). Unbound (an in-process run has no turn rows), every call fails.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Optional

from agents_debate.providers.base import AgentProvider, AgentResult

OFFERED_KINDS = ("connected", "human")


class OfferedProvider(AgentProvider):
    def __init__(self, kind: str, web_search: bool = True, **_ignored: object) -> None:
        if kind not in OFFERED_KINDS:
            raise ValueError(f"not an offered seat kind: {kind}")
        self.kind = kind
        self.web_search = web_search
        #: (kind, instruction, system prompt) -> the holder's answer; set by the runner.
        self.offer: Optional[Callable[[str, str, str], AgentResult]] = None

    def get_name(self) -> str:
        return self.kind

    def call_agent(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ) -> AgentResult:
        if self.offer is None:
            return AgentResult(False, "", [], {}, error="AGENT_OFFLINE")
        return self.offer(self.kind, instruction, system_prompt or "")

    def is_available(self) -> bool:
        return True

    def supports_web_research(self) -> bool:
        """A connected seat runs its CLI with the debate's search policy; a person has none."""
        return self.kind == "connected" and self.web_search
