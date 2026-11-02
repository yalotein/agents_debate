"""Resolve optional local tools for opt-in acceptance probes."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def configured_path(
    environment_variable: str, executable_fallback: str | None = None
) -> Path | None:
    """Resolve an explicit executable path or a PATH lookup without host-specific defaults."""
    configured = os.environ.get(environment_variable)
    if configured:
        candidate = Path(configured).expanduser()
        resolved = shutil.which(str(candidate)) if not candidate.is_absolute() else None
        candidate = Path(resolved) if resolved else candidate
        return candidate if candidate.is_file() and os.access(candidate, os.X_OK) else None

    if executable_fallback:
        resolved = shutil.which(executable_fallback)
        if resolved:
            candidate = Path(resolved)
            return candidate if candidate.is_file() and os.access(candidate, os.X_OK) else None
    return None
