"""Why a queued debate waits, read with the debate, without services (I-088; NEW-697).

Since migration ``0009_claim_running_cap.sql`` a queued debate also waits while the two running
places of its workspace are held, and the API said ``queued`` alone for both waits, so the room
could not tell a missing runner from the cap. A debate's output names it now: ``waiting_for`` is
``workspace_running_cap`` while the workspace's places are held, ``runner`` when a place is free
and no runner has taken the debate, and null for a debate that is not queued.

The count is the claim's, in the statement that reads the debate: what holds a place is a debate
of the workspace, other than this one, running or paused, with a runner whose lease still stands.
The count itself on a real Postgres, and the same answer on HTTP, the CLI and MCP, is
``tests/test_face_behaviour.py`` in tier 2.
"""

from __future__ import annotations

from typing import get_args

from agents_debate.service import control, debates
from agents_debate.service.debate_schema import WaitingFor
from tests.service.test_lineage import D, SEATS, WHEN, Rows, Stored, ctx

HELD = control.RUNNING_LIMIT  # the design's two, written out in test_shared_limits


def stored(status: str, held: int) -> Stored:
    """A store whose one debate is in ``status``, and whose answer to the count is ``held``: the
    debates of its workspace that hold a running place. The debate's row carries the count after
    its other columns; the second statement, the seats, answers with two."""
    columns = (
        D, "team_x", "Should X?", "Should X?", "", "en", {}, status, None, 1, "u-host", WHEN,
        None, None, 4, False, None, 3, held,
    )  # fmt: skip
    seat = (SEATS[0]["id"], 0, "active", SEATS[0]["name"], "support", "claude_code", "", None,
            None, None, None, None, None)  # fmt: skip
    return Stored([columns], [seat, seat])


def read(status: str, held: int):
    return debates.read(ctx(stored(status, held)), D)


def test_a_queued_debate_names_what_it_waits_for():
    """The two waits the one status ``queued`` used to cover: the workspace's places are held, or
    a place is free and no runner has taken the debate."""
    under = read("queued", HELD)
    assert (under.status, under.waiting_for) == ("queued", "workspace_running_cap")
    assert read("queued", HELD + 1).waiting_for == "workspace_running_cap"
    assert read("queued", HELD - 1).waiting_for == "runner"  # one place free
    assert read("queued", 0).waiting_for == "runner"


def test_a_debate_that_is_not_queued_names_nothing():
    """A running, paused, draft or ended debate waits for nothing, whatever its workspace holds."""
    for status in ("running", "paused", "draft", "completed", "stopped", "failed"):
        assert read(status, HELD).waiting_for is None, status


def test_the_values_are_the_two_names_and_no_other():
    assert get_args(WaitingFor) == ("runner", "workspace_running_cap")


def test_the_count_is_the_claim_s_and_comes_with_the_status_in_one_statement():
    """Migration ``0009`` leaves a queued debate at its cap and writes no event: the count is taken
    where the claim takes it, over the debates a live runner holds. It rides in the statement
    that reads the status, so the two are one read of the store, and the seats are the only other.
    """
    conn = stored("queued", HELD)

    got = debates.read(ctx(conn), D)

    assert got.waiting_for == "workspace_running_cap"
    assert len(conn.statements) == 2 and "FROM agents_debate.seats" in conn.statements[1]
    statement = " ".join(conn.statements[0].split())
    for part in (
        "h.tenant = d.tenant AND h.id <> d.id",  # the workspace's other debates
        "h.status IN ('running', 'paused')",  # running, or paused until the pause lands
        "h.runner_id IS NOT NULL AND h.lease_until > now()",  # a runner's lease that stands
    ):
        assert part in statement, part


def test_a_list_of_debates_reads_no_count_and_one_statement_for_all_its_rows():
    """The list is polled while debates run: its rows are summaries, and no row costs a read. Why
    a queued debate waits is read by ``debates.get``, the room's own read."""
    rows = [
        Rows((D, "T", "Should X?", "en", "queued", None, "u", WHEN, None, 0, False, 3,
              {"claude_code": 2}, None, {})) for _ in range(3)
    ]  # fmt: skip
    conn = Stored(rows)  # one statement, answered with every row

    page = debates.list_debates(ctx(conn), debates.ListRequest())

    assert len(page.items) == 3 and all(item.status == "queued" for item in page.items)
    assert len(conn.statements) == 1 and "lease_until" not in conn.statements[0]
    assert "waiting_for" not in type(page.items[0]).model_fields
