"""Sanitized failure diagnostics.

Failures are logged with their cause but without payload text: the exception
type and stack frames always, the exception message only with DEBATE_DEBUG=1
(messages can carry debate text, agent names or paths).
"""

import logging
import os
import sys
import traceback
from pathlib import Path
from typing import Optional


def log_failure(logger: logging.Logger, what: str, cause: Optional[str] = None) -> None:
    """Log why ``what`` failed.

    ``cause`` must be a fixed, payload-free string (AgentResult.error values
    are). Call inside an ``except`` block to also record the active exception.
    """
    parts = [what]
    if cause:
        parts.append(f"cause: {cause}")
    exc_type, _, tb = sys.exc_info()
    if exc_type is not None:
        frames = " <- ".join(
            f"{Path(f.filename).name}:{f.lineno} {f.name}"
            for f in reversed(traceback.extract_tb(tb))
        )
        parts.append(f"{exc_type.__name__} at {frames}")
    logger.warning("; ".join(parts))
    if exc_type is not None and os.getenv("DEBATE_DEBUG") == "1":
        logger.debug("%s: full exception", what, exc_info=True)
