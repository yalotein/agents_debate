"""Settings of gate tier 2 (``scripts/gate_local.sh --tier 2``) and its throwaway guard.

The gate exports these after it has started a throwaway Postgres and the agents_memory
platform. Without them a tier-2 test skips in tier 1, and a skip in tier 2 fails the gate.
``pace_sign_in`` keeps the sign-ins of the whole run under what the platform allows one address.
"""

import os
import time
from collections import deque
from collections.abc import Callable
from urllib.parse import urlsplit

import pytest

QA_DSN = os.getenv("AGENTS_MEMORY_TEST_QA_DSN", "")
OWNER_DSN = os.getenv("AGENTS_MEMORY_TEST_OWNER_DSN", "")
PLATFORM_URL = os.getenv("AD_PLATFORM_URL", "")

requires_tier2 = [
    pytest.mark.tier2,
    pytest.mark.skipif(
        not (QA_DSN and OWNER_DSN and PLATFORM_URL), reason="SKIPPED: AGENTS_MEMORY_TEST_QA_DSN"
    ),
]


def throwaway(dsn: str) -> bool:
    """A test DSN must name a loopback host and a database whose name holds qa or test."""
    parts = urlsplit(dsn)
    database = parts.path.lstrip("/")
    loopback = parts.hostname in {"127.0.0.1", "localhost", "::1"}
    return loopback and ("qa" in database or "test" in database)


MINUTE = 60.0
#: agents_memory lets one client address make 50 anonymous requests a minute, and while 50 are in
#: the minute it refuses everything else from that address, a signed-in request too (its
#: ``platform/rate_limit.py``). The gate runs that default, which ``service/test_publish_live.py``
#: counts on. A sign-in is anonymous and the whole gate is one address, loopback. Wave K's web
#: tests open nine sessions for every round of looks, and a run came to hold 50 sign-ins in one
#: minute: the keys page's Check signed in as the 50th and the platform refused that session's
#: first call. So the suite keeps its own sign-ins under the limit: ``person``, ``token`` and the
#: browsers' ``sign_in`` call ``pace_sign_in`` first. That leaves nine of the fifty for the
#: anonymous calls that go through none of them (a mailed link, a password set, a refused
#: credential).
SIGN_INS_A_MINUTE = 40
_sign_ins: deque[float] = deque()


def pace_sign_in(
    clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep
) -> None:
    """Before a sign-in: returns at once, or once fewer than ``SIGN_INS_A_MINUTE`` sign-ins were
    made in the minute gone. ``clock`` and ``sleep`` are the test's, for one without services."""
    while True:
        now = clock()
        while _sign_ins and _sign_ins[0] <= now - MINUTE:
            _sign_ins.popleft()
        if len(_sign_ins) < SIGN_INS_A_MINUTE:
            break
        sleep(_sign_ins[0] + MINUTE - now)
        _sign_ins.popleft()  # waited for, so out of the minute, whatever the clock's rounding
    _sign_ins.append(now)
