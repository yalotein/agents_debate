"""The one error catalogue of agents_debate (design 20 section 4.3, design 40 section 4).

``CODES`` maps a code to its HTTP status and exit code. Shared codes keep agents_memory's
name, status and exit code (ruling B25). Both texts and both hints of every code live in the
locale files as ``error.<CODE>.message`` and ``error.<CODE>.hint``. An error that comes from
agents_memory itself (identity pass-through, memory front door) is passed on unchanged as
:class:`AmError`: AM's code, status and body, both texts included.
"""

from __future__ import annotations

from typing import Any

from .i18n import tr

#: code -> (HTTP status, exit code)
CODES: dict[str, tuple[int, int]] = {
    "INTERNAL_ERROR": (500, 1),
    "VALIDATION_ERROR": (400, 3),
    "CONFIRMATION_REQUIRED": (400, 3),
    "TOKEN_INVALID": (400, 3),
    "PAYLOAD_TOO_LARGE": (413, 3),
    "AGENT_CARD_INVALID": (422, 3),
    "AGENT_PROTOCOL_UNSUPPORTED": (422, 3),
    "RATE_LIMITED": (429, 4),
    "STORE_UNAVAILABLE": (503, 4),
    "INTERVENTION_QUEUE_FULL": (429, 4),
    "WORKSPACE_RUN_LIMIT": (429, 4),
    "IDENTITY_UNAVAILABLE": (503, 4),
    "MEMORY_UNAVAILABLE": (503, 4),
    "MEMORY_CONTRACT_MISMATCH": (503, 4),
    "NO_RUNNER_FOR_KIND": (503, 4),
    "AGENT_UNREACHABLE": (502, 4),
    "UNAUTHORIZED": (401, 5),
    "INVALID_CREDENTIALS": (401, 5),
    "OWNER_REQUIRED": (403, 5),
    "PINNED_KEY_NOT_ALLOWED": (403, 5),
    "HOST_REQUIRED": (403, 5),
    "SEAT_NOT_YOURS": (403, 5),
    "SENDER_NOT_BOUND": (403, 5),
    "NOT_FOUND": (404, 6),
    "WORKSPACE_NOT_AVAILABLE": (404, 6),
    "RESULT_NOT_READY": (404, 6),
    "CONFLICT": (409, 7),
    "DEBATE_STATE_CONFLICT": (409, 7),
    "TURN_ALREADY_CLOSED": (409, 7),
    "SEAT_TAKEN": (409, 7),
    "AGENT_NOT_VERIFIED": (409, 7),
    "AGENT_IN_USE": (409, 7),
}

#: Exit code by HTTP status, for a code AD does not own (one AM passes on, such as LAST_OWNER).
EXIT_BY_STATUS = {400: 3, 401: 5, 403: 5, 404: 6, 409: 7, 413: 3, 422: 3, 429: 4, 502: 4, 503: 4}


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

    def envelope(self, lang: str, request_id: str | None) -> dict[str, Any]:
        return error_body(self.code, lang, self.details, request_id)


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

    def envelope(self, lang: str, request_id: str | None) -> dict[str, Any]:
        return self.body  # AM's texts are already in the caller's language


def error_body(
    code: str, lang: str, details: dict[str, Any] | None = None, request_id: str | None = None
) -> dict[str, Any]:
    """``{"error": {code, message, message_zh, request_id, details}}`` in AM's shape."""
    if code not in CODES:
        code = "INTERNAL_ERROR"
    return {
        "error": {
            "code": code,
            "message": tr(f"error.{code}.message", lang),
            "message_zh": tr(f"error.{code}.message", "zh"),
            "request_id": request_id,
            "details": dict(details or {}),
        }
    }


def exit_code(code: str, status: int) -> int:
    """The CLI exit code of an error: AD's own table, else the status family, else 1."""
    if code in CODES:
        return CODES[code][1]
    return EXIT_BY_STATUS.get(status, 1)
