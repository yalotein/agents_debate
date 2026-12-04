"""``agents-debate runner [--kinds claude_code,a2a]``: claims queued debates and runs their debaters.

Design 10 section 5, ruling B10. The runner opens no port and holds no user credential: it
talks to the store as ``ad_runner`` (``AD_RUNNER_DSN``) and to agent CLIs on this machine. At
start it runs the read canary of each kind it was asked for (E13) and offers a kind only when its
canary was refused; a kind ``--kinds`` does not name is neither offered nor asked for, so a runner
for ``codex`` or ``a2a`` alone needs no Claude Code CLI (NEW-710). It
offers ``a2a`` (remote agents, design 11 section 9.2) only with a valid Fernet ``AD_SECRET_KEY``,
which must be the one the API seals credentials with: a turn whose credential it does not open
fails ``AGENT_AUTH``. ``codex`` it offers only with ``AD_ENABLE_CODEX=1`` and when the Codex read
canary printed REFUSED on this host (D6, ruling F35): the switch is read before anything is
asked, and the service takes a Codex seat only while a runner that passed is live (ruling F98).
Then it
claims a debate with a lease and an epoch, runs it in a thread of its own (``drive.Driver``),
says it is alive every 15 s, and on SIGTERM kills its children and puts its debates back in the
queue. Limits: 20 held debates, 2 CLI children at once; for a2a seats one turn in flight per
agent and 4 outbound calls at once per workspace, 16 in all (``providers.a2a.slots``).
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
from agents_debate.providers.codex_provider import codex_enabled

from . import store
from .canary import REFUSED, read_canary, read_codex_canary, refusal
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
    if not kinds or not set(kinds) <= {*store.LOCAL_KINDS, "a2a"}:
        parser.error(tr("cli.runner.bad_kinds", lang))
    if "a2a" in kinds and not secret_key_ok():
        print(tr("cli.runner.no_secret_key", lang), file=sys.stderr)
        return 2
    if "codex" in kinds and not codex_enabled():  # D6: the switch, read before anything is asked
        print(tr("cli.runner.codex_off", lang, prog="runner"), file=sys.stderr)
        return 2
    if not os.environ.get("AD_RUNNER_DSN", "").strip():
        print(tr("cli.runner.no_dsn", lang), file=sys.stderr)
        return 2
    problem = store.preflight()  # ruling F57: fail clearly when agents_memory's store is down
    if problem is not None:
        print(tr(f"cli.runner.{problem}", lang), file=sys.stderr)
        return 4
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from ..utils.diagnostics import keep_credentials_out_of_logs

    keep_credentials_out_of_logs()  # on the handler just made: no record logs a credential
    # Each kind's read canary is asked for that kind alone (NEW-710): a runner asked for `codex`
    # or `a2a` alone needs no Claude Code CLI. The claim hands it no debate with a seat of a kind
    # it does not offer (`ad_claim_debate`, `local_kinds <@ kinds`), and the judge it starts is a
    # judge seat's kind or a local debater's, so no CLI of a kind not asked for is started.
    if "codex" in kinds:  # ruling F35: asked as Claude's canary is, below
        verdict, lines = read_codex_canary()
        if verdict != REFUSED:
            refusal(lines, "runner", "codex", lang)
            return 1
    if "claude_code" in kinds:
        verdict, lines = read_canary()
        if verdict != REFUSED:
            refusal(lines, "runner", "claude_code", lang)
            return 1
    shutdown = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: shutdown.set())
    return run(kinds, shutdown)


def secret_key_ok() -> bool:
    from agents_debate.providers.a2a import A2AError, fernet

    try:
        fernet()
    except A2AError:
        return False
    return True


def new_runner_id() -> str:
    """What a runner calls itself in the store, and in ``debate.started`` and ``debate.resumed``:
    its process and a random suffix, never the machine's name. Those events are read by every
    member of the workspace, and the id was ``hostname:pid:hex`` (ADSEC-3). The host still goes
    to ``store.seen`` on its own, for the doctor's count, which names no host."""
    return f"{os.getpid()}:{secrets.token_hex(6)}"


def run(kinds: list[str], shutdown: threading.Event) -> int:
    """Claim and run debates until ``shutdown`` is set; then wait for the held ones to let go."""
    runner_id = new_runner_id()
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
