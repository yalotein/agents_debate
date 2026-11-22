"""Reading the JSON archives older versions wrote (``outputs/debate_*.json``).

The reader of ``agents-debate import-archive``; nothing writes archives any more (plan row 6.5).
An archive is untrusted data: it is checked for shape here and its text is never interpreted.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ARCHIVE_SCHEMA_VERSION = 1  # the last version written; 0 is an archive with no schema_version
STATUSES = {"completed", "aborted", "error"}


def parse_archive(raw: bytes | str) -> dict[str, Any]:
    """An archive's JSON; a missing schema is legacy v0, an unknown one is refused."""
    try:
        data = json.loads(raw)
    except (UnicodeError, ValueError, RecursionError) as exc:  # deep nesting too
        raise ValueError("Archive is unreadable or malformed") from exc
    version = data.get("schema_version", 0) if isinstance(data, dict) else None
    if type(version) is not int or version not in (0, ARCHIVE_SCHEMA_VERSION):
        raise ValueError("Archive format is unsupported")
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("metadata"), dict)
        or not isinstance(data.get("messages"), list)
        or not isinstance(data.get("termination"), dict)
        or (data.get("conclusion") is not None and not isinstance(data.get("conclusion"), dict))
    ):
        raise ValueError("Archive format is unsupported")
    return data


def read_archive(path: str | Path) -> dict[str, Any]:
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise ValueError("Archive is unreadable or malformed") from exc
    return parse_archive(raw)


def archive_status(metadata: dict[str, Any]) -> str:
    """Normalize archive status; legacy archives without one were completed."""
    status = metadata.get("status")
    if status is None:
        return "completed"
    return status if isinstance(status, str) and status in STATUSES else "unknown"
