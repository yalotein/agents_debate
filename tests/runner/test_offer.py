"""What ``seats.offer`` stores while an offered seat's turn waits (design 11 section 9.3, E7).

The store itself is tier 2 (``tests/integration/test_run_and_waits.py``); here a store that
answers as the real one would, and can refuse a commit, shows what the offer's transactions
hold. An offer whose commit was refused is made again and stored once (R2 lenses:ADENG-20), and
a human seat nobody holds fails its turn at once instead of waiting its whole deadline
(R2 lenses:ADENG-25), in a row the accept transaction of the speech takes (R2 fixes:ADFIX-2-1).
So does a human seat whose holder is still on it but no longer a member of the workspace
(R3 fixes:ADFIX-3-1).
"""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import psycopg

from agents_debate.runner import accepted, seats, store

CLAIM = store.Claim("d1", "r1", 1, False)
TURN = {"id": "t1", "seat": "Lin", "seat_id": "s-lin", "round": 1, "stage": "opening"}
LOOKED = 20  # looks after which the wait is ended, as a stop would end it


class Store:
    """The turn's row and the debate's events. A transaction's writes land when its commit does;
    the first ``refused`` commits are refused and land nothing. Once the turn is offered or
    claimed, a holder who is there answers on the ``answers_on``-th look. ``holder`` false: the
    seat was released; ``gone``: its holder is no longer a member of the workspace, and still on
    it. The accept-once write of a speech (``accepted.py``) takes an ``offered``, ``claimed`` or
    ``submitted`` row, as the store's does, and no other."""

    def __init__(
        self, refused: int = 0, holder: bool = True, answers_on: int = 2, gone: bool = False
    ):
        self.status, self.text, self.error, self.seq = "pending", None, None, None
        self.holder, self.answers_on, self.gone = holder, answers_on, gone
        self.events: list[tuple[str, dict]] = []
        self.offers = 0  # the writes to ``offered`` that landed
        self.looks, self.commits = 0, 0
        self.left = refused  # the commits still to refuse
        self.deadline = datetime.now(UTC) + timedelta(minutes=30)  # the debate row's

    @contextmanager
    def held(self, _claim):
        pending: list = []
        yield Conn(self, pending)
        self.commits += 1
        if self.left:
            self.left -= 1
            raise psycopg.OperationalError("the connection was lost at the commit")
        for land in pending:
            land()

    def offer(self) -> None:
        self.status, self.offers = "offered", self.offers + 1

    def fail(self) -> None:
        self.status, self.error = "offered", "AGENT_OFFLINE"

    def accept(self, status: str, code: str | None) -> None:
        self.status, self.error, self.seq = status, code, len(self.events) + 1

    def wait(self, _seconds: float) -> bool:
        """The runner's wait between looks; a stop ends it."""
        return self.looks >= LOOKED


ACCEPTS = ("offered", "claimed", "submitted")  # what the accept-once write takes


class Conn:
    """A transaction's connection: its writes wait in ``pending`` for the commit."""

    def __init__(self, store: Store, pending: list):
        self.store, self.pending = store, pending

    def execute(self, sql, params=None):
        row, updated = self._answer(" ".join(sql.split()), params)
        return SimpleNamespace(fetchone=lambda: row, rowcount=updated, fetchall=lambda: [])

    def _answer(self, sql: str, params) -> tuple:
        """``(the row one read answers, the rows one write updated)`` for the statement."""
        store, pending = self.store, self.pending
        taken = store.status in ("offered", "claimed")
        if sql.startswith("UPDATE agents_debate.turns SET status = 'offered', error_code"):
            # As the statement says: no code yet, and offered to nobody, or claimed by a
            # departed holder.
            if store.error is None and (
                store.status in ("pending", "offered") or (store.status == "claimed" and params[-1])
            ):
                pending.append(store.fail)
                return None, 1
            return None, 0  # a holder claimed it meanwhile, or its code is on the row already
        if sql.startswith("UPDATE agents_debate.turns SET status = 'offered', instruction"):
            if store.status != "pending":  # offered before a resume: still waited on
                return None, 0
            pending.append(store.offer)
            return (datetime.now(UTC) + timedelta(seconds=900),), 1
        if sql.startswith("SELECT s.user_id IS NULL AND t.claimed_at IS NULL"):
            return (not store.holder and store.status != "claimed", store.gone), 0
        if sql.startswith("SELECT status, text, error_code"):
            store.looks += 1
            if taken and store.holder and store.looks >= store.answers_on:
                store.status, store.text = "submitted", "My speech."
            return (store.status, store.text, store.error, store.status == "claimed", False), 0
        if sql.startswith("UPDATE agents_debate.turns SET error_code = %s"):  # the look's end
            return None, int(taken)
        # The accept transaction of the speech (``accepted.py``).
        if sql.startswith("SELECT speech_seq IS NOT NULL"):
            return (store.seq is not None,), 0
        if sql.startswith("SELECT error_code FROM agents_debate.turns"):
            return (store.error,), 0
        if sql.startswith("UPDATE agents_debate.turns SET status = %s, text = %s"):  # accept once
            if store.status not in ACCEPTS:
                return None, 0  # the store updates no row: this runner no longer holds the turn
            pending.append(lambda: store.accept(params[0], params[4]))
            return None, 1
        if sql.startswith("UPDATE agents_debate.debates SET engine_state"):
            return None, 1
        if sql.startswith(
            "SELECT deadline_at FROM agents_debate.debates"
        ):  # the transaction's last read
            return (store.deadline,), 0
        raise AssertionError(sql)


def wired(monkeypatch, fake: Store) -> None:
    """The store the offer talks to: its transactions and its event writes."""
    monkeypatch.setattr(store, "held", fake.held)
    monkeypatch.setattr(
        store,
        "append",
        lambda conn, _claim, kind, payload, **_kw: conn.pending.append(
            lambda: fake.events.append((kind, payload))
        )
        or 7,
    )


def driver(fake: Store, wait=None) -> SimpleNamespace:
    return SimpleNamespace(
        turn=dict(TURN),
        claim=CLAIM,
        engine=SimpleNamespace(agents={}),
        web_search=False,
        cancel=SimpleNamespace(wait=wait or fake.wait),
        abandon=lambda: None,
    )


def test_an_offer_whose_commit_was_refused_is_made_again_and_stored_once(monkeypatch):
    """R2 lenses:ADENG-20: the turn was marked offered before its transaction committed, so a
    refused commit left it never offered while the runner went on looking at the pending row,
    until the debate was stopped or the runner restarted."""
    fake = Store(refused=1)
    wired(monkeypatch, fake)

    result = seats.offer(driver(fake), "human", "Speak.", "Be honest.")

    assert result.success is True and result.result == "My speech."
    assert fake.commits >= 3  # the refused one, the one that offered, the one that read the answer
    assert fake.offers == 1  # offered again after the refusal, and landed once
    assert [kind for kind, _payload in fake.events] == ["turn.offered"]


def test_a_human_seat_nobody_holds_fails_its_turn_at_once(monkeypatch):
    """R2 lenses:ADENG-25: a human seat whose holder left it had every later turn offered to
    nobody, and each waited its whole deadline (900 s) before it failed."""
    fake = Store(holder=False)
    wired(monkeypatch, fake)

    result = seats.offer(driver(fake), "human", "Speak.", "Be honest.")

    assert result.error == "AGENT_OFFLINE"
    # ``offered`` with its code, through no offer: the row the accept transaction takes
    # (R2 fixes:ADFIX-2-1), left ``pending`` no later write could store.
    assert (fake.status, fake.error, fake.offers, fake.looks) == ("offered", "AGENT_OFFLINE", 0, 0)
    assert fake.events == []  # nobody is offered a turn nobody can take


def test_the_failure_of_a_seat_nobody_holds_is_stored_by_the_accept_transaction(monkeypatch):
    """R2 fixes:ADFIX-2-1: the failure was coded on the ``pending`` row. The accept-once write of
    the speech takes ``offered``, ``claimed`` and ``submitted`` rows only: it updated no row, the
    accept transaction raised ``LeaseLost`` and stored nothing, the runner dropped the debate,
    and three reclaims later it ended ``failed``/``reclaim_limit`` with no result."""
    fake = Store(holder=False)
    wired(monkeypatch, fake)
    result = seats.offer(driver(fake), "human", "Speak.", "Be honest.")
    assert result.error == "AGENT_OFFLINE"
    failed = {"agent_name": "Lin", "content": "",
              "metadata": {"speech_failed": True, "error_code": result.error}}  # fmt: skip

    with store.held(CLAIM) as conn:  # what the speaker node's failure goes into next
        stored = accepted.speech(conn, CLAIM, TURN, [failed], {}, None, 0, {})

    assert (fake.status, fake.error) == ("failed", "AGENT_OFFLINE")
    assert [(kind, payload["code"]) for kind, payload in fake.events] == [
        ("speech.failed", "AGENT_OFFLINE")
    ]  # fmt: skip
    assert (
        stored == fake.deadline
    )  # the row's deadline, as the transaction read it after (ADFIX-2-4)


def test_a_holder_who_leaves_during_the_wait_ends_the_turn_at_the_next_look(monkeypatch):
    fake = Store()  # held when the turn is offered

    def wait(_seconds: float) -> bool:  # the holder leaves between two looks
        fake.holder = False
        return fake.looks >= LOOKED  # a stop, should the turn never end

    wired(monkeypatch, fake)
    result = seats.offer(driver(fake, wait), "human", "Speak.", "Be honest.")

    assert result.error == "AGENT_OFFLINE"
    assert [kind for kind, _payload in fake.events] == ["turn.offered"] and fake.error is not None
    assert fake.looks == 1  # not the 900 s of its deadline


def test_a_holder_removed_from_the_workspace_fails_the_turn_they_still_hold(monkeypatch):
    """R3 fixes:ADFIX-3-1: a membership ended outside ``members.remove`` (the memory service's
    own team screen and commands) left the seat's holder in place, and the runner, which knew
    only a released seat, waited each of that seat's turns out to its deadline (900 s), though
    the store's gate refuses a former member. The holder is looked up at every look now."""
    fake = Store()

    def wait(_seconds: float) -> bool:  # the owner removes the holder from the workspace
        fake.gone = True
        return fake.looks >= LOOKED  # a stop, should the turn never end

    wired(monkeypatch, fake)
    result = seats.offer(driver(fake, wait), "human", "Speak.", "Be honest.")

    assert result.error == "AGENT_OFFLINE"
    assert fake.holder is True  # the seat was not released: nothing but the lookup knew
    assert [kind for kind, _payload in fake.events] == ["turn.offered"]
    assert fake.looks == 1  # not the 900 s of its deadline


def test_a_turn_never_offered_to_a_departed_holder_fails_before_the_offer(monkeypatch):
    fake = Store(gone=True)
    wired(monkeypatch, fake)

    result = seats.offer(driver(fake), "human", "Speak.", "Be honest.")

    assert result.error == "AGENT_OFFLINE"
    assert (fake.status, fake.error, fake.offers, fake.looks) == ("offered", "AGENT_OFFLINE", 0, 0)
    assert fake.events == []


def test_a_turn_the_departed_holder_had_claimed_fails_at_once_too(monkeypatch):
    """The claim is the former member's, the only one the seat's holder could make; their answer
    could never pass the store's gate, so the turn is not waited to its deadline either."""
    fake = Store(gone=True)
    fake.status = "claimed"  # the holder took the turn before they left the workspace
    wired(monkeypatch, fake)

    result = seats.offer(driver(fake), "human", "Speak.", "Be honest.")

    assert result.error == "AGENT_OFFLINE"
    assert (fake.status, fake.error, fake.looks) == ("offered", "AGENT_OFFLINE", 0)


def test_a_claimed_turn_of_a_member_is_waited_on_as_before(monkeypatch):
    fake = Store()
    fake.status = "claimed"
    wired(monkeypatch, fake)

    assert seats.offer(driver(fake), "human", "Speak.", "Be honest.").result == "My speech."
    assert fake.error is None


def test_a_connected_seat_has_no_holder_to_lose(monkeypatch):
    """The rule is a human seat's alone (the store's own rows say so, tier 2): a connected
    seat's turn is offered and waited on as before."""
    remote = Store(answers_on=1)
    wired(monkeypatch, remote)

    answer = seats.offer(driver(remote), "connected", "Speak.", "Be honest.")

    assert answer.result == "My speech." and remote.offers == 1 and remote.error is None
