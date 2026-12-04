"""The memory front door: seven agents_memory tools over HTTP, with a version handshake.

Design 12 section 9 (rulings A9, B21). AD reaches memory only through
``POST {AD_PLATFORM_URL}/am/v1/tools/{name}``, with the caller's own bearer, forwarded and never
stored or logged. There is no connection string and no agents_memory import: AM resolves the
identity, checks live membership and applies its own limits.

``MEMORY_CONTRACT`` names each tool AD calls and every argument it may send. Before the first
call the handshake reads AM's tool catalogue (``GET /am/v1/tools``, which needs a credential)
and checks that each tool and argument exists and that the values AD sends are allowed. The
answer is cached for 10 minutes; ``doctor`` asks again each time. A mismatch is
``MEMORY_CONTRACT_MISMATCH``, naming the tool and the argument; AM not answering is
``MEMORY_UNAVAILABLE``. AM's own refusals (``CONFLICT``,
``WORKSPACE_NOT_AVAILABLE`` ...) pass on unchanged as :class:`AmError`.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from types import MappingProxyType
from typing import Any

from .errors import AmError, ApiError
from .identity import Platform

#: Tool -> the arguments AD sends (design 12 section 9.2). ``workspace_id`` is left out for a
#: personal workspace: AM then acts in the caller's own.
MEMORY_CONTRACT: MappingProxyType[str, tuple[str, ...]] = MappingProxyType(
    {
        "list_investigations": ("workspace_id", "limit"),
        "search_memory": ("query", "top_k", "workspace_id"),
        "recall_investigation": (
            "investigation_id",
            "budget_chars",
            "narrative",
            "with_items",
            "workspace_id",
        ),
        "start_investigation": ("investigation_id", "title", "workspace_id", "idempotency_key"),
        "record_finding": (
            "investigation_id",
            "summary",
            "detail",
            "status",
            "workspace_id",
            "idempotency_key",
        ),
        "record_ruled_out": (
            "investigation_id",
            "direction",
            "reason",
            "workspace_id",
            "idempotency_key",
        ),
        "record_claim_provenance": (
            "investigation_id",
            "claim",
            "source_ref",
            "source_title",
            "stance",
            "source_metadata",
            "workspace_id",
            "idempotency_key",
        ),
    }
)
#: (tool, argument) -> the values AD sends, which the tool's schema must allow.
CONTRACT_VALUES: MappingProxyType[tuple[str, str], tuple[str, ...]] = MappingProxyType(
    {
        ("record_finding", "status"): ("open", "decided"),
        ("record_claim_provenance", "stance"): ("support", "contradict"),
    }
)
HANDSHAKE_TTL = 600.0


def contract_mismatch(catalog: Any) -> dict[str, str] | None:
    """The first way AM's tool catalogue breaks ``MEMORY_CONTRACT``, as details, or None."""
    tools = catalog.get("tools") if isinstance(catalog, dict) else None
    if not isinstance(tools, list):
        return {"tool": "*", "reason": "no_catalog"}
    schemas = {t.get("name"): t.get("input_schema") for t in tools if isinstance(t, dict)}
    properties: dict[str, dict] = {}
    for tool, arguments in MEMORY_CONTRACT.items():
        schema = schemas.get(tool)
        if not isinstance(schema, dict):
            return {"tool": tool, "reason": "missing_tool"}
        found = schema.get("properties")
        properties[tool] = found if isinstance(found, dict) else {}
        for argument in arguments:
            if argument not in properties[tool]:
                return {"tool": tool, "argument": argument, "reason": "missing_argument"}
    for (tool, argument), wanted in CONTRACT_VALUES.items():
        spec = properties[tool][argument]
        allowed = spec.get("enum") if isinstance(spec, dict) else None
        if not isinstance(allowed, list) or not set(wanted) <= set(allowed):
            return {"tool": tool, "argument": argument, "reason": "value_not_allowed"}
    return None


class MemoryFrontDoor:
    """The seven memory tools of one AM platform, called as whoever's bearer is passed."""

    def __init__(self, platform: Platform, *, clock: Callable[[], float] = time.monotonic):
        self.platform = platform
        self._clock = clock
        self._checked: tuple[float, dict[str, str] | None] | None = None
        self._lock = threading.Lock()

    def handshake(self, bearer: str, *, lang: str = "en", fresh: bool = False) -> None:
        """Check AM's catalogue against the contract (cached 10 minutes, or asked again and
        cached anew when ``fresh``); raises on a mismatch."""
        now = self._clock()
        with self._lock:
            checked = self._checked
        if fresh or checked is None or checked[0] <= now:
            body = self._send("GET", "/tools", bearer, None, lang)
            checked = (now + HANDSHAKE_TTL, contract_mismatch(body))
            with self._lock:
                self._checked = checked
        if checked[1] is not None:
            raise ApiError("MEMORY_CONTRACT_MISMATCH", checked[1])

    def call(
        self,
        tool: str,
        bearer: str,
        workspace: str | None,
        arguments: dict[str, Any],
        *,
        lang: str = "en",
    ) -> dict[str, Any]:
        """Run one contract tool in ``workspace``: a ``team_`` id is sent for AM to check; any
        other value is the caller's personal workspace, which AM takes from the bearer."""
        allowed = MEMORY_CONTRACT[tool]  # a tool outside the contract is a programming error
        extra = set(arguments) - set(allowed)
        if extra or "workspace_id" in arguments:
            raise ValueError(f"{tool}: arguments outside the memory contract: {sorted(extra)}")
        self.handshake(bearer, lang=lang)
        body = dict(arguments)
        if workspace is not None and workspace.startswith("team_"):
            body["workspace_id"] = workspace
        answer = self._send("POST", f"/tools/{tool}", bearer, body, lang)
        if not isinstance(answer, dict):
            raise ApiError("MEMORY_UNAVAILABLE")
        return answer

    def _send(self, method: str, path: str, bearer: str, body: Any, lang: str) -> Any:
        try:
            return self.platform.call(method, path, bearer=bearer, json=body, lang=lang)[1]
        except AmError:
            raise  # AM's own answer: its code, status and both texts
        except ApiError:
            raise ApiError("MEMORY_UNAVAILABLE") from None


_DOORS: dict[str, MemoryFrontDoor] = {}
_DOORS_LOCK = threading.Lock()


def front_door(platform: Platform) -> MemoryFrontDoor:
    """The one front door of the AM platform at ``platform.url``, so its handshake is shared."""
    with _DOORS_LOCK:
        return _DOORS.setdefault(platform.url, MemoryFrontDoor(platform))
