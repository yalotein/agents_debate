"""Membership is checked live: a removed member's next request fails with no restart.

The Wave 4 check, on the real agents_memory platform and Postgres (gate tier 2). Identity is
cached 30 s (design 12 TB2) but membership is not: the database gate ``ad_set_context`` asks
``am_member_role`` on every transaction. Here B's identity stays cached while A removes B
through AD's pass-through, and B's very next transaction is refused.
"""

import pytest
from psycopg import errors

from agents_debate.errors import AmError
from agents_debate.identity import Platform, workspace_of
from agents_debate.web_session import forward
from tests.service.support import join, new_team, person
from tests.store.support import connect, gate
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def test_a_removed_member_is_refused_on_the_next_request():
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    api = Platform()  # one long-lived API process: its identity cache survives the removal
    sent: list[str] = []
    api.http.hooks["response"].append(lambda r, *args, **kw: sent.append(r.request.path_url))

    def request_as_b() -> str:
        principal = api.principal(b.token)
        with connect("AD_DSN") as conn:
            return gate(conn, workspace_of(principal, team), principal.user_id)

    assert request_as_b() == "member"
    status, _ = forward(
        api, "members.remove", bearer=a.token, path={"ws": team, "user_id": b.user_id}
    )
    assert status == 204
    with pytest.raises(errors.InsufficientPrivilege):
        request_as_b()
    assert sent.count("/am/v1/me") == 1  # B was still cached: the database said no
    # AM agrees, and its code passes through unchanged.
    with pytest.raises(AmError) as caught:
        forward(api, "members.list", bearer=b.token, path={"ws": team})
    assert caught.value.code == "WORKSPACE_NOT_AVAILABLE"
