"""What ``seats.offer`` stores while an offered seat's turn waits (design 11 section 9.3, E7).

The store itself is tier 2 (``tests/integration/test_run_and_waits.py``); here a store that
answers as the real one would, and can refuse a commit, shows what the offer's transactions
hold. An offer whose commit was refused is made again and stored once (R2 lenses:ADENG-20), and
a human seat nobody holds fails its turn at once instead of waiting its whole deadline
(R2 lenses:ADENG-25).
"""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import psycopg

from agents_debate.runner import seats, store

CLAIM = store.Claim("d1", "r1", 1, False)
TURN = {"id": "t1", "seat": "Lin", "seat_id": "s-lin", "round": 1, "stage": "opening"}
LOOKED = 20  # looks after which the wait is ended, as a stop would end it


class Store:
    """The turn's row and the debate's events. A transaction's writes land when its commit does;
    the first ``refused`` commits are refused and land nothing. Once the turn is offered or
    claimed, a holder who is there answers on the ``answers_on``-th look."""

    def __init__(self, refused: int = 0, holder: bool = True, answers_on: int = 2):
        self.status, self.text, self.error = "pending", None, None
        self.holder, self.answers_on = holder, answers_on
        self.events: list[tuple[str, dict]] = []
        self.offers = 0  # the writes to ``offered`` that landed
        self.looks, self.commits = 0, 0
        self.left = refused  # the commits still to refuse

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
        self.error = "AGENT_OFFLINE"

    def wait(self, _seconds: float) -> bool:
        """The runner's wait between looks; a stop ends it."""
        return self.looks >= LOOKED


class Conn:
    """A transaction's connection: its writes wait in ``pending`` for the commit."""

    def __init__(self, store: Store, pending: list):
        self.store, self.pending = store, pending

    def execute(self, sql, params=None):
        row, updated = self._answer(" ".join(sql.split()))
        return SimpleNamespace(fetchone=lambda: row, rowcount=updated, fetchall=lambda: [])

    def _answer(self, sql: str) -> tuple:
        """``(the row one read answers, the rows one write updated)`` for the statement."""
        store, pending = self.store, self.pending
        taken = store.status in ("offered", "claimed")
        if sql.startswith("UPDATE agents_debate.turns SET status = 'offered'"):
            if store.status != "pending":  # offered before a resume: still waited on
                return None, 0
            pending.append(store.offer)
            return (datetime.now(UTC) + timedelta(seconds=900),), 1
        if sql.startswith("SELECT s.user_id IS NULL AND t.claimed_at IS NULL"):
            return (not store.holder and store.status != "claimed",), 0
        if sql.startswith("UPDATE agents_debate.turns SET error_code = 'AGENT_OFFLINE'"):
            if not store.holder and store.status != "claimed" and store.error is None:
                pending.append(store.fail)
                return None, 1
            return None, 0  # a holder claimed it meanwhile
        if sql.startswith("SELECT status, text, error_code"):
            store.looks += 1
            if taken and store.holder and store.looks >= store.answers_on:
                store.status, store.text = "submitted", "My speech."
            return (store.status, store.text, store.error, store.status == "claimed", False), 0
        if sql.startswith("UPDATE agents_debate.turns SET error_code = %s"):  # the look's end
            return None, int(taken)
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
    assert (fake.status, fake.error, fake.offers, fake.looks) == ("pending", "AGENT_OFFLINE", 0, 0)
    assert fake.events == []  # nobody is offered a turn nobody can take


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


def test_a_connected_seat_has_no_holder_to_lose(monkeypatch):
    """The rule is a human seat's alone (the store's own rows say so, tier 2): a connected
    seat's turn is offered and waited on as before."""
    remote = Store(answers_on=1)
    wired(monkeypatch, remote)

    answer = seats.offer(driver(remote), "connected", "Speak.", "Be honest.")

    assert answer.result == "My speech." and remote.offers == 1 and remote.error is None
