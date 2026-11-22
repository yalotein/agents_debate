"""``agents-debate runner [--kinds claude_code]``: claims queued debates and runs their debaters.

Design 10 section 5, ruling B10. The runner opens no port and holds no user credential: it
talks to the store as ``ad_runner`` (``AD_RUNNER_DSN``) and to agent CLIs on this machine. At
start it runs the read canary (E13) and offers a kind only when the canary was refused. Then it
claims a debate with a lease and an epoch, runs it in a thread of its own (``drive.Driver``),
says it is alive every 15 s, and on SIGTERM kills its children and puts its debates back in
the queue. Limits: 20 held debates, 2 CLI children at once.
"""

from __future__ import annotations

import argparse
import logging
import os
import secrets
import signal
import socket
import sys
import threading
import time

import psycopg

from agents_debate import __version__
from agents_debate.i18n import reader_lang, tr
from agents_debate.providers import process

from . import store
from .canary import REFUSED, claude_read_canary
from .drive import HEARTBEAT_SECONDS, Driver

logger = logging.getLogger(__name__)

HELD_MAX, CHILDREN_MAX = 20, 2
IDLE_SECONDS = 1.0  # between claims when nothing is queued


def main(argv: list[str] | None = None) -> int:
    lang = reader_lang([])  # AGENTS_DEBATE_LANG, which the CLI sets from --lang, then LANG
    parser = argparse.ArgumentParser(
        prog="agents-debate runner", description=tr("cli.cmd.runner", lang), allow_abbrev=False
    )
    parser.add_argument("--kinds", default="claude_code", help=tr("cli.flag.kinds", lang))
    args = parser.parse_args(argv)
    kinds = sorted({kind.strip() for kind in args.kinds.split(",") if kind.strip()})
    if not kinds or not set(kinds) <= set(store.LOCAL_KINDS):
        parser.error(tr("cli.runner.bad_kinds", lang))
    if "codex" in kinds:  # D6, E13: there is no read canary for Codex yet
        print(tr("cli.runner.codex_off", lang, prog="runner"), file=sys.stderr)
        return 2
    if not os.environ.get("AD_RUNNER_DSN", "").strip():
        print(tr("cli.runner.no_dsn", lang), file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    verdict, lines = claude_read_canary()
    if verdict != REFUSED:
        print("\n".join(lines), file=sys.stderr)
        print(
            tr("cli.runner.canary_failed", lang, prog="runner", kind="claude_code"), file=sys.stderr
        )
        return 1
    shutdown = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: shutdown.set())
    return run(kinds, shutdown)


def run(kinds: list[str], shutdown: threading.Event) -> int:
    """Claim and run debates until ``shutdown`` is set; then wait for the held ones to let go."""
    runner_id = f"{socket.gethostname()}:{os.getpid()}:{secrets.token_hex(3)}"
    process.CHILD_SLOTS = threading.Semaphore(CHILDREN_MAX)
    held: dict[str, threading.Thread] = {}
    seen_at = 0.0
    logger.info("runner %s offers %s", runner_id, ",".join(kinds))
    while not shutdown.is_set():
        claim = None
        try:
            if time.monotonic() - seen_at >= HEARTBEAT_SECONDS:
                store.seen(runner_id, kinds, __version__, socket.gethostname())
                seen_at = time.monotonic()
            held = {key: thread for key, thread in held.items() if thread.is_alive()}
            if len(held) < HELD_MAX:
                claim = store.claim(runner_id, kinds)
        except psycopg.OperationalError as exc:
            logger.warning("store unavailable: %s", type(exc).__name__)
        if claim is None:
            shutdown.wait(IDLE_SECONDS)
            continue
        logger.info("debate %s claimed at epoch %s", claim.debate_id, claim.epoch)
        thread = threading.Thread(target=Driver(claim, shutdown).run, name=claim.debate_id)
        thread.start()
        held[claim.debate_id] = thread
    for thread in held.values():
        thread.join(timeout=30)
    return 0
