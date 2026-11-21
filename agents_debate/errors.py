"""API error codes of agents_debate: code to HTTP status and exit code (design 20 section 4.3).

Shared codes keep agents_memory's name, status and exit code (ruling B25). An error that comes
from agents_memory itself (identity pass-through, memory front door) is passed on unchanged as
:class:`AmError`: AM's code, status and body, both texts included. The texts of AD's own codes
live in the locale files (design 40 section 4).
"""

from __future__ import annotations

from typing import Any

#: code -> (HTTP status, exit code)
CODES: dict[str, tuple[int, int]] = {
    "VALIDATION_ERROR": (400, 3),
    "UNAUTHORIZED": (401, 5),
    "WORKSPACE_NOT_AVAILABLE": (404, 6),
    "IDENTITY_UNAVAILABLE": (503, 4),
}


class ApiError(Exception):
    """One of AD's own codes, with machine-readable details (never a secret)."""

    def __init__(self, code: str, details: dict[str, Any] | None = None) -> None:
        if code not in CODES:
            raise ValueError(f"unknown error code {code}")
        super().__init__(code)
        self.code = code
        self.details = details or {}

    @property
    def status(self) -> int:
        return CODES[self.code][0]


class AmError(ApiError):
    """An error envelope from agents_memory, kept as AM sent it: its code, status and body."""

    def __init__(self, status: int, body: dict[str, Any]) -> None:
        Exception.__init__(self, body["error"]["code"])
        self.code = body["error"]["code"]
        self.details = body["error"].get("details") or {}
        self.body = body
        self._status = status

    @property
    def status(self) -> int:
        return self._status
