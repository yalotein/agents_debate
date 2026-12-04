"""The debate config holds no secret (RC-28, DSEC-10)."""

import pytest
from pydantic import ValidationError

from agents_debate.core.config import DebateConfig


def test_the_config_holds_no_memory_login():
    """Wave 8 row 8.1: memory goes through agents_memory's front door with the caller's own
    bearer, so the debate config has no DSN, key or memory scope to leak (RC-12)."""
    with pytest.raises(ValidationError):
        DebateConfig(topic="m", memory={"dsn": "postgresql://u:DSN_CANARY@h/db"})
