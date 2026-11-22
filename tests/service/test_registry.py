"""The CAPS registry refuses a missing face without a reason (design 20 section 3.1)."""

from types import MappingProxyType

import pytest

from agents_debate.service import debates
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
    ],
)
def test_a_broken_row_fails_at_import(changes):
    with pytest.raises(ValueError):
        cap(**changes)


def test_ids_cli_paths_and_tool_names_are_unique_and_the_waves_so_far_are_complete():
    for attribute in ("id", "cli", "mcp", "http"):
        values = [getattr(c, attribute) for c in CAPS if getattr(c, attribute)]
        assert len(values) == len(set(values)), attribute
    assert set(BY_ID) == set(PASS_THROUGH) | {
        "debates.create", "debates.list", "debates.get", "debates.update", "debates.delete",
        "system.doctor", "events.list", "debates.start", "debates.pause", "debates.resume",
        "debates.stop", "interventions.post",
    }  # fmt: skip
    delete = BY_ID["debates.delete"]
    assert delete.mcp is None and delete.face_reason["mcp"] == "administration"
    assert delete.destructive and delete.success == 204
    stop = BY_ID["debates.stop"]  # the CLI needs --yes, the web app asks first (row 5.4)
    assert stop.destructive and not any(BY_ID[f"debates.{c}"].destructive
                                        for c in ("start", "pause", "resume"))  # fmt: skip
