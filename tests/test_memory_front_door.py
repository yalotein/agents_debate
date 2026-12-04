"""The memory front door without services (plan row 8.1; design 12 sections 9.1, 9.9).

The handshake check is a pure function of AM's tool catalogue; the memory contract on real
services is ``tests/contract/test_memory_front_door.py`` (tier 2, and agents_memory's gate).
"""

import re
from pathlib import Path

import pytest

from agents_debate.errors import ApiError
from agents_debate.identity import Platform
from agents_debate.memory import (
    CONTRACT_VALUES,
    MEMORY_CONTRACT,
    MemoryFrontDoor,
    contract_mismatch,
)

ROOT = Path(__file__).resolve().parents[1]


def catalogue() -> dict:
    """A catalogue that meets the contract, shaped like ``GET /am/v1/tools``."""
    tools = []
    for tool, arguments in MEMORY_CONTRACT.items():
        properties: dict = {name: {"type": "string"} for name in arguments}
        for (owner, argument), values in CONTRACT_VALUES.items():
            if owner == tool:
                properties[argument] = {"type": "string", "enum": [*values, "uncertain"]}
        tools.append({"name": tool, "input_schema": {"properties": properties}})
    return {"tools": tools}


def test_seven_tools_and_a_catalogue_that_meets_them():
    assert len(MEMORY_CONTRACT) == 7  # design 12 section 0: the contract needs seven, not six
    assert contract_mismatch(catalogue()) is None


def test_each_break_names_the_tool_and_the_argument():
    missing_tool = catalogue()
    missing_tool["tools"] = [t for t in missing_tool["tools"] if t["name"] != "record_ruled_out"]
    assert contract_mismatch(missing_tool) == {"tool": "record_ruled_out", "reason": "missing_tool"}

    renamed = catalogue()
    finding = next(t for t in renamed["tools"] if t["name"] == "record_finding")
    del finding["input_schema"]["properties"]["idempotency_key"]
    assert contract_mismatch(renamed) == {
        "tool": "record_finding", "argument": "idempotency_key", "reason": "missing_argument"
    }  # fmt: skip

    narrowed = catalogue()
    source = next(t for t in narrowed["tools"] if t["name"] == "record_claim_provenance")
    source["input_schema"]["properties"]["stance"]["enum"] = ["support"]
    assert contract_mismatch(narrowed) == {
        "tool": "record_claim_provenance", "argument": "stance", "reason": "value_not_allowed"
    }  # fmt: skip
    assert contract_mismatch({"error": "nope"}) == {"tool": "*", "reason": "no_catalog"}


def test_an_agents_memory_without_the_coded_items_fails_the_handshake():
    """I-048 a: recall at start asks ``with_items``, which carries each still-open line's gap, so
    an agents_memory without the argument is a contract mismatch, like one without ``narrative``."""
    older = catalogue()
    recall = next(t for t in older["tools"] if t["name"] == "recall_investigation")
    del recall["input_schema"]["properties"]["with_items"]
    assert contract_mismatch(older) == {
        "tool": "recall_investigation", "argument": "with_items", "reason": "missing_argument"
    }  # fmt: skip


def test_an_unreachable_platform_is_memory_unavailable_and_arguments_stay_in_the_contract():
    door = MemoryFrontDoor(Platform("http://127.0.0.1:9"))  # discard port: nothing answers
    with pytest.raises(ApiError) as down:
        door.handshake("sk_am_throwaway")
    assert down.value.code == "MEMORY_UNAVAILABLE"
    with pytest.raises(ValueError):
        door.call("record_finding", "sk_am_throwaway", None, {"quote": "not sent"})
    with pytest.raises(ValueError):  # the workspace travels in its own parameter
        door.call("list_investigations", "sk_am_throwaway", None, {"workspace_id": "team_x"})


def test_agents_debate_holds_no_memory_database_path():
    """Design 12 TB4: no DSN, no agents_memory import, anywhere in the package."""
    banned = re.compile(r"AGENTS_MEMORY_DSN|^\s*(from|import)\s+(extensions|agents_memory)\b", re.M)
    hits = [
        str(path.relative_to(ROOT))
        for path in (ROOT / "agents_debate").rglob("*.py")
        if banned.search(path.read_text(encoding="utf-8"))
    ]
    assert hits == []
    assert not (ROOT / "agents_debate" / "utils" / "memory.py").exists()


def test_doctor_asks_memory_again_past_the_handshake_cache():
    """W8-07: doctor notices AM going away inside the 10-minute cache an earlier start filled."""
    from agents_debate.memory import front_door
    from agents_debate.service.context import Ctx
    from agents_debate.service.doctor import memory_check

    platform = Platform("http://127.0.0.1:9/doctor")  # its own door: nothing answers
    door = front_door(platform)
    door._checked = (door._clock() + 600, None)  # a start passed the handshake a moment ago
    door.handshake("sk_am_throwaway")  # a debate call is answered from the cache
    ctx = Ctx(None, "en", "r", platform, None, bearer="sk_am_throwaway")
    assert memory_check(ctx).cause == "memory_unavailable"


def test_doctor_asks_identity_again_past_the_principal_cache():
    """W8: after AM stops, doctor must not show identity ok from the 30 s cache next to memory."""
    import hashlib

    from agents_debate.identity import OK_TTL, Principal
    from agents_debate.service.context import Ctx
    from agents_debate.service.doctor import identity_check

    platform, bearer = Platform("http://127.0.0.1:9/doctor-identity"), "sk_am_throwaway"
    principal = Principal("u1", None, "key", "personal", None, "en")
    key = hashlib.sha256(bearer.encode()).hexdigest()
    platform._remember(key, platform._clock() + OK_TTL, principal)  # resolved a moment ago
    assert platform.principal(bearer) is principal  # a request is answered from the cache
    ctx = Ctx(None, "en", "r", platform, None, bearer=bearer)
    assert identity_check(ctx).cause == "identity_unavailable"
