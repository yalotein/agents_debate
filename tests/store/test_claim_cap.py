"""The claim keeps two debates running at once for a workspace, on the gate's throwaway database
(final review remainder, I-077; design 10 section 6 size limits, design 12 "Runs").

``ad_claim_debate`` (migration ``0009_claim_running_cap.sql``) counts, under a lock every claim
takes for its whole call, the debates a live runner still holds, and takes no queued debate of a
workspace at ``control.RUNNING_LIMIT``: the claim goes on to another workspace's debate or to
nothing, and the debate waits until a place is free. What holds a place is a debate ``running`` or
``paused`` whose runner's lease stands; one whose lease ran out holds none, so the workspace's own
debate is taken back as before. The runner keeps the count honest after a stall (I-087): its
heartbeat and its writes renew a lease only while it lives, so a runner that was silent for longer
than one lease gives its debate up instead of taking a place back. Gate tier 2 only.
"""

import threading
from importlib.resources import files
from types import SimpleNamespace

import pytest

from agents_debate import migrate
from agents_debate.runner import drive, store
from agents_debate.service import control
from tests.runner.support import events, one, status, wait_until
from tests.store.support import connect, make_team, new_user
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

#: A kind no seat has. Only the debates this file seeds carry it, so a claim made here never meets
#: the claude_code and a2a debates other tests leave behind. One leftover it can meet: a debate
#: whose seats need no local kind has an empty local_kinds, which every runner offers. The
#: assertions name this file's debates alone; such a leftover may be taken, as any runner takes it.
KINDS = ["cap"]
#: A second kind no seat has, for another workspace's debates: a runner that offers it alone meets
#: none of this file's other debates.
OTHER_KINDS = ["cap-other"]
CLAIM = "SELECT claimed_id::text FROM agents_debate.ad_claim_debate(%s, %s, %s)"
SEED = (
    "INSERT INTO agents_debate.debates (tenant, topic, created_by, status, queued_at, local_kinds,"
    " runner_id, lease_until, lease_epoch, reclaims, started_at, engine_state, paused_at) VALUES"
    " (%s, 'Two at a time', %s, %s, timestamptz '2000-01-01' + make_interval(days => %s), %s, %s,"
    " now() + make_interval(secs => %s), 3, %s, CASE WHEN %s THEN now() END,"
    " CASE WHEN %s THEN '{}'::jsonb END, CASE WHEN %s = 'paused' THEN now() END) RETURNING id::text"
)


@pytest.fixture
def rooms():
    """Two workspaces, ``mine`` and ``theirs``. Every debate seeded in either is closed after the
    test, whatever it found: a queued row left behind would be met by a later test's claim."""
    owner, other = new_user(), new_user()
    seeded: list[str] = []
    yield SimpleNamespace(
        mine=make_team(owner), owner=owner, theirs=make_team(other), other=other, seeded=seeded
    )
    one(
        "UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL, lease_until = NULL"
        " WHERE id = ANY(%s) AND status IN ('queued', 'running', 'paused') RETURNING id",
        seeded,
    )


def seed(
    rooms,
    order: int,
    *,
    status: str = "queued",
    whose: str = "mine",
    kinds: str = KINDS[0],
    runner: str | None = None,
    lease: int | None = None,
    reclaims: int = 0,
) -> str:
    """A debate of ``rooms[whose]`` in ``status``, queued ``order`` days into 2000: the claim meets
    the test's debates in that order and before anything another test left. A running or paused one
    was started and is ``runner``'s, with a lease of ``lease`` seconds from now (a negative one ran
    out) and ``reclaims`` reclaims behind it."""
    workspace, by = (rooms.mine, rooms.owner) if whose == "mine" else (rooms.theirs, rooms.other)
    started = status != "queued"
    (debate_id,) = one(
        SEED,
        workspace,
        by,
        status,
        order,
        f"{{{kinds}}}",
        runner,
        lease,
        reclaims,
        started,
        started,
        status,
    )
    rooms.seeded.append(debate_id)
    return debate_id


def held(workspace: str) -> int:
    """The debates of ``workspace`` a live runner holds now, as the claim counts them."""
    (count,) = one(
        "SELECT count(*) FROM agents_debate.debates WHERE tenant = %s"
        " AND status IN ('running', 'paused') AND runner_id IS NOT NULL AND lease_until > now()",
        workspace,
    )
    return count


def waiting_claims() -> int:
    """Claims the runner role is waiting for a lock in right now."""
    return one(
        "SELECT count(*) FROM pg_stat_activity WHERE usename = 'ad_runner'"
        " AND wait_event_type = 'Lock' AND query ~ 'ad_claim_debate'"
    )[0]


def run(sql: str, *params) -> None:
    """A statement of the test's own, as the throwaway owner, with nothing read back."""
    with connect("owner") as conn:
        conn.execute(sql, params)


def ends(debate: str) -> None:
    """The debate ends, as the runner ends it (runner/ending.py): its place is free again."""
    run(
        "UPDATE agents_debate.debates SET status = 'completed', status_reason = 'max_rounds',"
        " runner_id = NULL, lease_until = NULL, ended_at = now() WHERE id = %s",
        debate,
    )


def takes_none_of(*debates: str) -> None:
    """A claim from here takes none of ``debates``: they wait. Whatever else it takes is another
    test's leftover (``KINDS``)."""
    claim = store.claim("cap-runner", KINDS)
    assert claim is None or claim.debate_id not in debates


def stalls(debate: str) -> None:
    """What a runner's heartbeat silent for longer than one lease leaves: the lease ran out, and
    nothing else changed."""
    run(
        "UPDATE agents_debate.debates SET lease_until = now() - interval '1 second' WHERE id = %s",
        debate,
    )


def leased(debate: str):
    """When the debate's lease runs out."""
    return one("SELECT lease_until FROM agents_debate.debates WHERE id = %s", debate)[0]


def test_a_workspace_runs_two_debates_then_the_claim_takes_another_workspace_s(rooms):
    """I-077: three debates queued in one workspace and one in another. The claims take the first
    two of the workspace and then the other workspace's; when one of the two ends, the third is
    taken. Before the migration the third claim took the workspace's third debate."""
    first, second, third = (seed(rooms, order) for order in range(3))
    elsewhere = seed(rooms, 3, whose="theirs")
    assert control.RUNNING_LIMIT == 2  # the design's number, written out

    taken = [store.claim("cap-runner", KINDS) for _ in range(control.RUNNING_LIMIT + 1)]

    assert [claim.debate_id for claim in taken] == [first, second, elsewhere]
    assert not any(claim.resumed for claim in taken)
    assert events(first, "debate.started") == 1 and events(third, "debate.started") == 0
    assert held(rooms.mine) == control.RUNNING_LIMIT and held(rooms.theirs) == 1
    # Nothing of the workspace is left to take: it is at its cap and its third debate waits.
    takes_none_of(third)
    assert status(third) == ("queued", None) and events(third, "debate.started") == 0

    ends(second)  # one of the two ends: its place is free again
    last = store.claim("cap-runner", KINDS)
    assert last is not None and last.debate_id == third and not last.resumed
    assert held(rooms.mine) == control.RUNNING_LIMIT


def test_a_workspace_s_own_debate_whose_lease_ran_out_is_taken_back_and_no_queued_one(rooms):
    """The reclaim rule: a workspace with two running debates, one past its lease. The claim takes
    that one back and no queued one, so the cap never strands a workspace's own running debate.
    Back, it holds its place again: the queued debate waits until one of the two ends."""
    live = seed(rooms, 0, status="running", runner="alive-runner", lease=60)
    dead = seed(rooms, 1, status="running", runner="dead-runner", lease=-5, reclaims=1)
    waiting = seed(rooms, 2)
    elsewhere = seed(rooms, 3, whose="theirs")

    back = store.claim("second-runner", KINDS)

    assert back is not None and back.debate_id == dead and back.resumed
    (resumed,) = one(
        "SELECT payload FROM agents_debate.events WHERE debate_id = %s AND type = 'debate.resumed'",
        dead,
    )
    assert (resumed["reclaims"], resumed["epoch"]) == (2, back.epoch) and back.epoch == 4
    assert one("SELECT runner_id FROM agents_debate.debates WHERE id = %s", live) == (
        "alive-runner",
    )  # the live one is left to its runner

    after = store.claim("second-runner", KINDS)  # the workspace is at two again
    assert (
        after is not None and after.debate_id == elsewhere and status(waiting) == ("queued", None)
    )
    assert events(waiting, "debate.started") == 0

    ends(live)
    place = store.claim("second-runner", KINDS)
    assert place is not None and place.debate_id == waiting


def test_a_runner_claims_only_the_debates_whose_local_kinds_it_offers(rooms):
    """NEW-710 (wave M row M.4): a runner asked for ``codex`` alone, or ``a2a`` alone, asks no
    Claude canary, so nothing may hand it a debate with a ``claude_code`` seat. The claim takes a
    debate only while its ``local_kinds`` (what ``debates.start`` wrote: the kinds of its local and
    a2a seats) are among the runner's kinds, the oldest first; ``debate.started`` names the runner
    and its epoch, and no kind. A debate whose seats need no local kind (connected, human) is
    every runner's."""
    claude, codex, mixed = (
        seed(rooms, order, kinds=kinds)
        for order, kinds in enumerate(("claude_code", "codex", "claude_code,codex"), 1)
    )
    pulled = seed(rooms, 4, kinds="")

    def takes(kinds: list[str]) -> str | None:
        claim = store.claim("kinds-runner", kinds)
        if claim is None:
            return None
        (started,) = one(
            "SELECT payload FROM agents_debate.events WHERE debate_id = %s"
            " AND type = 'debate.started'",
            claim.debate_id,
        )
        assert started == {"runner_id": "kinds-runner", "epoch": claim.epoch}
        ends(claim.debate_id)  # its place is free for the next claim
        return claim.debate_id

    assert takes(["codex"]) == codex  # the claude_code debate, older, waits for another runner
    assert takes(["codex"]) == pulled
    assert takes(["codex"]) is None and status(claude) == status(mixed) == ("queued", None)
    assert takes(["a2a"]) is None
    assert takes(["claude_code"]) == claude
    assert takes(["claude_code"]) is None  # the mixed one holds a codex seat
    assert takes(["claude_code", "codex"]) == mixed


def test_a_debate_whose_lease_ran_out_holds_no_place(rooms):
    """What counts for the cap is a lease that stands. A debate still ``running`` whose runner's
    lease ran out holds no place, whoever offers its kinds: the workspace's queued debates are
    taken while it waits for a runner that offers its own kind."""
    orphan = seed(rooms, 0, status="running", kinds="a2a", runner="remote-runner", lease=60)
    one_of_two = seed(rooms, 1)
    two_of_two = seed(rooms, 2)

    first = store.claim("cap-runner", KINDS)  # one place was the a2a debate's
    assert first is not None and first.debate_id == one_of_two
    takes_none_of(two_of_two)  # the a2a debate holds the workspace's other place
    assert status(two_of_two) == ("queued", None)

    # That runner died: its lease ran out, and with it the place it held.
    run(
        "UPDATE agents_debate.debates SET lease_until = now() - interval '1 second' WHERE id = %s",
        orphan,
    )
    third = store.claim("cap-runner", KINDS)
    assert third is not None and third.debate_id == two_of_two
    assert status(orphan) == ("running", None)  # untouched: this runner offers no a2a seat


def test_a_stalled_runner_s_heartbeat_renews_no_lease_that_ran_out(rooms, monkeypatch):
    """I-087: a runner's heartbeat renews its lease only while the lease lives. Its runner was
    silent for longer than one lease, so the lease ran out and the debate holds no place: a
    second runner's claims take the workspace's two queued debates meanwhile. Waking, the
    heartbeat does not renew the lease: the runner gives the debate up as it does for any lost
    lease, the row stays as a crash leaves it, and the workspace runs two, not three. Before the
    change the heartbeat renewed the lease with no check."""
    older = [seed(rooms, order, kinds=OTHER_KINDS[0]) for order in range(control.RUNNING_LIMIT)]
    stalled = seed(rooms, 2)  # the only debate a runner offering KINDS alone meets
    claim = store.claim("stalled-runner", KINDS)
    assert claim is not None and claim.debate_id == stalled
    monkeypatch.setattr(drive, "HEARTBEAT_SECONDS", 0.2)  # each poll of the watcher renews
    driver = drive.Driver(claim, threading.Event())
    watcher = threading.Thread(target=driver.watch, daemon=True)
    watcher.start()
    try:
        born = leased(stalled)
        wait_until(lambda: leased(stalled) > born, 10, "a heartbeat while the lease lives")
        stalls(stalled)
        ran_out = leased(stalled)
        both = KINDS + OTHER_KINDS
        taken = [store.claim("second-runner", both) for _ in range(control.RUNNING_LIMIT)]
        assert [c.debate_id for c in taken] == older  # while it stalled, both places went to claims
        watcher.join(10)  # the runner wakes: its next heartbeat finds the lease gone
        assert not watcher.is_alive() and driver.abandoned.is_set()  # the debate is given up
    finally:
        driver.done.set()
        watcher.join(10)

    assert leased(stalled) == ran_out  # not renewed
    assert status(stalled) == ("running", None)  # and otherwise as a crash leaves it
    assert held(rooms.mine) == control.RUNNING_LIMIT  # two, not three
    takes_none_of(stalled)  # at two, the stalled debate waits for a place
    ends(older[0])
    back = store.claim("second-runner", both)
    assert back is not None and back.debate_id == stalled  # a place free: taken back, as before
    assert one("SELECT reclaims FROM agents_debate.debates WHERE id = %s", stalled) == (1,)


def test_a_stalled_runner_s_write_after_its_lease_ran_out_takes_no_place_back(rooms):
    """I-087, the other road to three: the stalled runner wakes and stores an event, as every
    write of its accept transaction does, with the statement that renews the lease. It lands only
    while the lease lives: refused with nothing stored, and the workspace runs two, not three."""
    older = [seed(rooms, order, kinds=OTHER_KINDS[0]) for order in range(control.RUNNING_LIMIT)]
    stalled = seed(rooms, 2)
    claim = store.claim("stalled-runner", KINDS)
    assert claim is not None and claim.debate_id == stalled
    stalls(stalled)
    both = KINDS + OTHER_KINDS
    taken = [store.claim("second-runner", both) for _ in range(control.RUNNING_LIMIT)]
    assert [c.debate_id for c in taken] == older

    with pytest.raises(store.LeaseLost), store.held(claim) as conn:  # the runner wakes and writes
        store.append(conn, claim, "round.started", {"stage": "opening"}, round_=1)

    assert events(stalled, "round.started") == 0
    assert held(rooms.mine) == control.RUNNING_LIMIT  # two, not three


def test_a_paused_debate_its_runner_has_not_let_go_keeps_the_place(rooms):
    """A pause lands at the next turn boundary, and a resume hands a still-held debate straight back
    to running with no claim (``control.resume``), so a paused debate whose runner still holds it is
    the one road by which a workspace could pass two running without a claim. It holds its place
    until the runner lets go; then the place is the queue's."""
    seed(rooms, 0, status="running", runner="busy-runner", lease=60)
    paused = seed(rooms, 1, status="paused", runner="busy-runner", lease=60)
    waiting = seed(rooms, 2)
    elsewhere = seed(rooms, 3, whose="theirs")

    claim = store.claim("cap-runner", KINDS)
    assert claim is not None and claim.debate_id == elsewhere
    assert status(waiting) == ("queued", None) and status(paused) == ("paused", None)

    # The turn's boundary: the runner lets go, as store.release does.
    run(
        "UPDATE agents_debate.debates SET runner_id = NULL, lease_until = NULL WHERE id = %s",
        paused,
    )
    claim = store.claim("cap-runner", KINDS)
    assert claim is not None and claim.debate_id == waiting


def test_two_claims_at_once_cannot_both_find_the_last_place(rooms):
    """The count is taken under a lock of the claim's own, one for every claim: claims that start
    together wait for it, each counts what the claims before it took, and two places are two
    claims, never three, in the queue's order. Before the migration nothing waited: each claim
    counted what the others had not yet written. The lock is one for every claim, not one per
    workspace: while the first claim is open, a claim of another workspace, which has a place to
    spare, waits for it too."""
    first, second, third = (seed(rooms, order) for order in range(3))
    far = seed(rooms, 0, whose="theirs", kinds=OTHER_KINDS[0])
    found: dict[str, object] = {}

    def claim_from_a_thread(name: str, kinds: list[str]) -> None:
        try:
            with connect("AD_RUNNER_DSN") as conn, conn.transaction():
                found[name] = conn.execute(CLAIM, (name, kinds, 45)).fetchone()
        except Exception as exc:  # read by the test, once the thread is joined
            found[name] = exc

    threads = [
        threading.Thread(target=claim_from_a_thread, args=claim)
        for claim in (("later", KINDS), ("far", OTHER_KINDS))
    ]
    try:
        with connect("AD_RUNNER_DSN") as opening, opening.transaction():
            (taken,) = opening.execute(CLAIM, ("opening", KINDS, 45)).fetchone()
            assert taken == first  # taken, and not committed: the other two cannot see it yet
            for thread in threads:
                thread.start()
            wait_until(lambda: waiting_claims() == 2, 5, "both claims waiting on the claim's lock")
            assert found == {}  # waiting for the lock, not racing past it
    finally:
        for thread in threads:  # the opening transaction is committed, or was rolled back
            thread.join(10)
    assert not any(thread.is_alive() for thread in threads)

    for name, answer in found.items():
        assert not isinstance(answer, Exception), (name, answer)
    # One at a time after the opening claim: the first finds the last place and takes the older of
    # the two debates left; the second finds the workspace full and takes none of its debates.
    assert [row[0] for row in found.values() if row and row[0] in (first, second, third)] == [
        second
    ]
    assert found["far"] == (far,)  # the other workspace's claim, taken after its wait
    assert status(third) == ("queued", None) and held(rooms.mine) == control.RUNNING_LIMIT
    assert held(rooms.theirs) == 1


def test_two_claims_over_two_capped_workspaces_cannot_deadlock(rooms):
    """The deadlock a lock per workspace could run into (the migration's header): two workspaces
    at their cap, two debates queued in each. With a lock per workspace, a claim holds its first
    workspace's lock from its first candidate on: started together, one claim would hold the second
    workspace's and go on to the first's, and the other would hold the first's while it waits for
    the second's. One lock for every claim: the claim that holds it waits for nothing when it goes
    on to the other workspace's debates, the claim started meanwhile waits for that one lock, and
    the three claims find both workspaces at their cap."""
    for order in range(control.RUNNING_LIMIT):  # each workspace at its cap, and two more queued
        seed(rooms, order, status="running", runner=f"busy-{order}", lease=60)
        seed(rooms, order, status="running", runner="away", lease=60, whose="theirs")
    mine = [seed(rooms, 0), seed(rooms, 3)]
    theirs = [seed(rooms, n, whose="theirs", kinds=OTHER_KINDS[0]) for n in (1, 2)]
    found: dict[str, object] = {}

    def claim_from_a_thread(name: str) -> None:
        try:
            with connect("AD_RUNNER_DSN") as conn, conn.transaction():
                found[name] = conn.execute(CLAIM, (name, KINDS + OTHER_KINDS, 45)).fetchone()
        except Exception as exc:  # read by the test, once the thread is joined
            found[name] = exc

    other = threading.Thread(target=claim_from_a_thread, args=("other",))
    try:
        with connect("AD_RUNNER_DSN") as holder, holder.transaction():
            assert take(holder, "holder", OTHER_KINDS) is None  # the other workspace is at its cap
            other.start()
            wait_until(lambda: waiting_claims() == 1, 5, "the other claim waiting on a lock")
            # Still inside that claim's transaction, it goes on to the first workspace's debates:
            # with one lock there is no second one to wait for.
            assert take(holder, "holder", KINDS + OTHER_KINDS) is None
    finally:
        other.join(10)  # the holder's transaction is committed, or was rolled back
    assert not other.is_alive()
    assert found["other"] is None, found["other"]  # no deadlock, and nothing to take

    assert [status(debate) for debate in (*mine, *theirs)] == [("queued", None)] * 4
    assert held(rooms.mine) == held(rooms.theirs) == control.RUNNING_LIMIT


def take(conn, runner: str, kinds: list[str] = KINDS) -> str | None:
    """One claim on ``conn``, as the runner's store makes it: the debate's id, or None."""
    row = conn.execute(CLAIM, (runner, kinds, 45)).fetchone()
    return row[0] if row else None


def test_the_rollback_twin_gives_back_the_claim_without_the_cap_and_0009_restores_it(rooms):
    """Ruling B9: each migration has a rollback twin. 0009's puts back the claim as 0002 wrote it,
    which counts nothing per workspace. Both files run here as ad_migrate, in one transaction that
    is then undone, so the claim the gate runs on is untouched."""
    queued = [seed(rooms, order) for order in range(control.RUNNING_LIMIT + 1)]
    up = migrate.discover()["0009_claim_running_cap.sql"]
    down = (
        files("agents_debate")
        .joinpath("migrations/rollback/0009_claim_running_cap.down.sql")
        .read_text()
    )

    class Undone(Exception):
        """Ends the transaction with nothing kept."""

    with connect("AD_MIGRATE_DSN") as conn:
        with pytest.raises(Undone), conn.transaction():
            conn.execute(down)
            assert [take(conn, f"old-{n}") for n in range(3)] == queued  # 0002's claim: no cap
            conn.execute(  # back to the queue, for the claim as 0009 writes it
                "UPDATE agents_debate.debates SET status = 'queued', runner_id = NULL,"
                " lease_until = NULL WHERE id = ANY(%s)",
                (queued,),
            )
            conn.execute(up)
            taken = [take(conn, f"new-{n}") for n in range(3)]
            assert taken[:2] == queued[:2] and queued[2] not in taken  # 0009's claim: the cap
            raise Undone

    assert [status(debate) for debate in queued] == [("queued", None)] * 3  # nothing was kept
    after = [store.claim(f"runner-{n}", KINDS) for n in range(3)]  # and the cap is where it was
    assert [claim.debate_id if claim else None for claim in after][:2] == queued[:2]
    assert all(claim is None or claim.debate_id != queued[2] for claim in after[1:])
