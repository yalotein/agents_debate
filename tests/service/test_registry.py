"""The CAPS registry refuses a missing face without a reason (design 20 section 3.1)."""

from types import MappingProxyType

import pytest

from agents_debate.service import card, debates
from agents_debate.service.registry import BY_ID, CAPS, FACES, Cap
from agents_debate.web_session import PASS_THROUGH


def cap(**changes):
    row = dict(
        id="debates.x",
        fn=debates.get,
        req=debates.DebateRef,
        res=debates.Debate,
        permission="member",
        http=("GET", "/ad/v1/w/{ws}/x"),
        cli="debates x",
        mcp="debate_x",
        faces=FACES,
    )
    return Cap(**{**row, **changes})


def test_a_whole_row_is_accepted():
    assert cap().scoped


@pytest.mark.parametrize(
    "changes",
    [
        {"faces": FACES - {"mcp"}, "mcp": None},  # missing without a reason
        {"face_reason": MappingProxyType({"mcp": "administration"})},  # reason for a face present
        {"faces": FACES - {"mcp"}, "face_reason": MappingProxyType({"mcp": "too_hard"})},
        {"faces": FACES - {"mcp"}, "face_reason": MappingProxyType({"mcp": "administration"})},
        {
            "faces": FACES - {"http"},
            "http": None,
            "face_reason": MappingProxyType({"http": "administration"}),
        },
        {"mcp_omit": MappingProxyType({"nothing": "administration"})},
        {"errors": MappingProxyType({"NO_SUCH_CODE": card.CardChanged})},  # outside the catalogue
        {  # an answer of one status code has one documented shape (design 20 section 4.2)
            "errors": MappingProxyType(
                {"AGENT_NOT_VERIFIED": card.CardChanged, "AGENT_IN_USE": card.CardChanged}
            ),
        },
    ],
)
def test_a_broken_row_fails_at_import(changes):
    with pytest.raises(ValueError):
        cap(**changes)


def test_agents_check_declares_the_shape_of_a_changed_cards_refusal():
    """I-041: the facts a person needs to compare a changed card are a contract, declared on the
    capability: the model the service dumps into the error is the one the faces document."""
    assert BY_ID["agents.check"].errors == {"AGENT_NOT_VERIFIED": card.CardChanged}
    assert not any(cap.errors for cap in CAPS if cap.id != "agents.check")


def test_ids_cli_paths_and_tool_names_are_unique_and_the_waves_so_far_are_complete():
    for attribute in ("id", "cli", "mcp", "http"):
        values = [getattr(c, attribute) for c in CAPS if getattr(c, attribute)]
        assert len(values) == len(set(values)), attribute
    assert set(BY_ID) == set(PASS_THROUGH) | {
        "debates.create", "debates.list", "debates.get", "debates.update", "debates.delete",
        "system.doctor", "events.list", "debates.start", "debates.pause", "debates.resume",
        "debates.stop", "interventions.post", "seats.assign", "turns.next", "turns.submit",
        "turns.decline", "agents.register", "agents.list", "agents.get", "agents.remove",
        "seat_tokens.create", "seat_tokens.list", "seat_tokens.revoke", "result.get",
        "agents.check",
        "ledger.get",  # Wave 7
        "bridges.bind", "bridges.list", "bridges.unbind",  # Wave 10
        "memory.publish",  # Wave 8
    }  # fmt: skip
    # B2: a remote agent's credential and trusting a changed card stay off MCP (design 20)
    assert BY_ID["agents.register"].mcp_omit == {"credential": "secret_in_or_out"}
    assert BY_ID["agents.check"].mcp_omit == {"accept_card": "administration"}
    delete = BY_ID["debates.delete"]
    assert delete.mcp is None and delete.face_reason["mcp"] == "administration"
    assert delete.destructive and delete.success == 204
    for cap_id in ("seat_tokens.create", "seat_tokens.list", "seat_tokens.revoke"):  # B2, B5
        assert BY_ID[cap_id].face_reason == {"mcp": "secret_in_or_out"}, cap_id
    assert BY_ID["agents.remove"].face_reason == {"mcp": "administration"}
    stop = BY_ID["debates.stop"]  # the CLI needs --yes, the web app asks first (row 5.4)
    assert stop.destructive and not any(BY_ID[f"debates.{c}"].destructive
                                        for c in ("start", "pause", "resume"))  # fmt: skip
