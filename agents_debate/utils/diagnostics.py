"""Sanitized failure diagnostics.

Failures are logged with their cause but without payload text: the exception
type and stack frames always, the exception message and a provider's quoted CLI
words only with DEBATE_DEBUG=1 (messages can carry debate text, agent names,
paths or a credential). One filter keeps every credential-shaped string out of
what a process logs (design 12, section 6).
"""

from __future__ import annotations

import io
import logging
import os
import re
import sys
import traceback
from collections.abc import Mapping
from pathlib import Path
from typing import Optional

#: What a provider error carries after this is the CLI's own words (``providers.process.cli_said``).
SAID = "; it said "

HIDDEN = "<redacted>"
#: What a credential looks like where it must never be written: the password of a connection
#: string, AM's session token (``ams_``), an AM key (``sk_am_``), a seat token (``sk_ad_seat_``)
#: and the value after ``Bearer``. A key's display prefix, the prefix and four characters, is
#: shorter than the eight these need and stays readable.
CREDENTIAL = re.compile(
    r"(?P<lead>://[^/\s:@]+:)(?P<password>[^@\s]+)(?=@)"
    r"|(?<![\w-])(?:ams_|sk_am_|sk_ad_seat_)[\w-]{8,}"
    r"|\bbearer\s+[\w.~+/=-]{8,}",
    re.IGNORECASE,
)  # fmt: skip


def hide(text: str) -> str:
    """``text`` with every credential-shaped string replaced by ``<redacted>``."""
    return CREDENTIAL.sub(lambda found: (found.group("lead") or "") + HIDDEN, text)


def _hidden(value: object) -> object:
    """A string with its credentials replaced; an argument of any other type as it is."""
    return hide(value) if isinstance(value, str) else value


class NoCredentials(logging.Filter):
    """Every record as it reaches a handler: its message, its string arguments and its traceback
    without a credential. The arguments stay in place (uvicorn's access formatter unpacks them)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = hide(str(record.msg))
        args = record.args
        if isinstance(args, tuple):
            record.args = tuple(_hidden(one) for one in args)
        elif isinstance(args, Mapping):
            record.args = {key: _hidden(one) for key, one in args.items()}
        if record.exc_info:
            kind, error, tb = record.exc_info
            trace = io.StringIO()
            traceback.print_exception(kind, error, tb, None, trace)  # as a formatter prints it
            record.exc_text = hide(trace.getvalue())
        return True


def keep_credentials_out_of_logs() -> None:
    """The filter on every handler of the root logger and on the last-resort handler, which takes
    a record no handler does. Call it where a process starts, once its handlers exist."""
    handlers: list[logging.Handler] = list(logging.getLogger().handlers)
    if logging.lastResort is not None:
        handlers.append(logging.lastResort)
    for handler in handlers:
        if not any(isinstance(one, NoCredentials) for one in handler.filters):
            handler.addFilter(NoCredentials())


def log_failure(logger: logging.Logger, what: str, cause: Optional[str] = None) -> None:
    """Log why ``what`` failed.

    The warning shows ``cause`` as far as it is the product's own words: the CLI-quoted words a
    provider error carries after ``"; it said"`` are payload and reach the log only with
    DEBATE_DEBUG=1, at DEBUG, like an exception message. Call inside an ``except`` block to also
    record the active exception.
    """
    parts = [what]
    fixed, _, said = (cause or "").partition(SAID)
    if fixed:
        parts.append(f"cause: {fixed}")
    exc_type, _, tb = sys.exc_info()
    if exc_type is not None:
        frames = " <- ".join(
            f"{Path(f.filename).name}:{f.lineno} {f.name}"
            for f in reversed(traceback.extract_tb(tb))
        )
        parts.append(f"{exc_type.__name__} at {frames}")
    logger.warning("; ".join(parts))
    if said and os.getenv("DEBATE_DEBUG") == "1":
        logger.debug("%s; it said %s", what, said)
    if exc_type is not None and os.getenv("DEBATE_DEBUG") == "1":
        logger.debug("%s: full exception", what, exc_info=True)
