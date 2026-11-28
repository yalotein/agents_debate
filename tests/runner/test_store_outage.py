"""A runner's writes through a store outage keep to one lease (B17 under I-087; ruling F102).

``Driver.persist`` tries the commit again without asking the model again, then one write that
stores what was produced and pauses the debate. Since row L.2 every write of a runner that renews
the lease asks one that still lives (``LIVE`` in ``runner/store.py``; its SQL is tier 2,
``tests/store/test_claim_cap.py``), and the heartbeat renews nothing while the store is away, so
the schedule is bounded by the lease: a lease has more than 28 s left when an outage begins, and
a write after it ran out is ``LeaseLost``. With six tries 10 s apart and the pause writes 30 s
apart, the first pause write came at 50 s and none ever landed (wave L review, WL-2). Here a
store that refuses until a given time, and a lease that runs out at a given time, stand in for
Postgres, with the production constants and a clock that does not wait; ``work`` stands for the
accept transaction.
"""

import threading
from contextlib import contextmanager

import psycopg

from agents_debate.runner import drive, store

#: The least a lease has left when an outage begins: the heartbeat renews it, and tests its clock
#: at each poll, so the last renewal is one heartbeat and one poll old at most.
LEAST = store.LEASE_SECONDS - drive.HEARTBEAT_SECONDS - drive.POLL_SECONDS


class Clock:
    now = 0.0


class Away:
    """The store. ``held`` is refused until ``back``, each refusal taking ``refuse_in`` (a connect
    refused at once, a lock that times out, a connect that times out). A write lands only while
    the lease lives, until ``lease_end``, as ``LIVE`` says."""

    def __init__(self, clock: Clock, back: float, lease_end: float, refuse_in: float = 0.0):
        self.clock, self.back, self.lease_end, self.refuse_in = clock, back, lease_end, refuse_in
        self.landed: list[tuple[str | None, float]] = []

    @contextmanager
    def held(self, _claim):
        if self.clock.now < self.back:
            self.clock.now += self.refuse_in
            raise psycopg.OperationalError("the store is away")
        yield self

    def work(self, _conn, reason):
        if self.clock.now >= self.lease_end:
            raise store.LeaseLost
        self.landed.append((reason, self.clock.now))


class Flag:
    """``abandoned``: its wait moves the clock by what the runner asked to wait."""

    def __init__(self, clock: Clock, stopped: bool = False):
        self.clock, self.stopped = clock, stopped

    def wait(self, seconds: float) -> bool:
        self.clock.now += max(0.0, seconds)
        return self.stopped


def through(monkeypatch, back: float, lease_end: float, refuse_in: float = 0.0, stopped=False):
    """``persist`` through an outage that ends at ``back``, the lease running out at ``lease_end``:
    what it returned, the store and the clock when it ended."""
    clock = Clock()
    away = Away(clock, back, lease_end, refuse_in)
    monkeypatch.setattr(store, "held", away.held)
    monkeypatch.setattr(drive.time, "monotonic", lambda: clock.now)
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())
    driver.abandoned = Flag(clock, stopped)  # type: ignore[assignment]
    try:
        return driver.persist(away.work), away, clock
    except (store.LeaseLost, drive.Abandoned) as lost:
        return type(lost).__name__, away, clock


def lease_ends() -> list[int]:
    return list(range(int(LEAST), store.LEASE_SECONDS + 1))


def test_the_commit_tries_end_inside_one_lease():
    """The pause writes begin where the commit tries end, and must begin while the lease still
    lives in the worst case, or the pause can never land."""
    assert (drive.STORE_TRIES - 1) * drive.STORE_GAP < LEAST


def test_an_outage_that_ends_more_than_one_gap_before_the_lease_runs_out_keeps_the_speech(
    monkeypatch,
):
    """The commit, or the pause with the speech stored: one write lands, and the model is not
    asked again (B17), for every outage the store answers more than one write's gap before the
    lease runs out, whatever the lease had left and however long each refusal took."""
    landed = 0
    for refuse_in, said in (
        (0.0, "refused at once"),
        (2.0, "a lock timeout"),
        (5.0, "a connect timeout"),
    ):
        for lease_end in lease_ends():
            outage = 0.0
            while outage <= lease_end - drive.STORE_GAP:
                result, away, _ = through(monkeypatch, outage, lease_end, refuse_in)
                where = (said, outage, lease_end)
                assert result in (True, False), where  # neither LeaseLost nor Abandoned
                assert away.landed == [
                    (None if result else "store_unavailable", away.landed[0][1])
                ], where
                assert outage <= away.landed[0][1] < lease_end, where
                landed += 1
                outage += 0.5
    assert landed > 3000  # the loops ran: eighteen leases, each with its outages, three ways


def test_an_outage_that_outlasts_the_lease_writes_nothing_after_it(monkeypatch):
    """I-087 stands: the runner keeps to its clock until the store answers, and the write that
    finds the lease run out is refused; the debate is left as a crash leaves it."""
    for lease_end in lease_ends():
        for outage in (lease_end, lease_end + 0.5, lease_end + 20):
            result, away, clock = through(monkeypatch, outage, lease_end)
            assert (result, away.landed) == ("LeaseLost", []), (outage, lease_end)
            assert clock.now >= outage  # it waited for the store, not for the lease


def test_a_short_outage_is_committed_and_a_longer_one_pauses_with_the_speech_stored(monkeypatch):
    lease_end = float(store.LEASE_SECONDS)
    for outage, commit in ((20.0, True), (25.0, True), (26.0, False), (40.0, False)):
        result, away, _ = through(monkeypatch, outage, lease_end)
        assert result is commit, outage
        ((reason, at),) = away.landed
        assert reason == (None if commit else "store_unavailable"), outage
        assert outage <= at < outage + drive.STORE_GAP  # the next write on the clock


def test_a_runner_stopped_during_the_outage_leaves_the_debate_as_it_is(monkeypatch):
    result, away, _ = through(monkeypatch, 10.0, float(store.LEASE_SECONDS), stopped=True)

    assert (result, away.landed) == ("Abandoned", [])
