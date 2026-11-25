"""A check that finds a changed card answers with both cards (I-041, NEW-364): five fields of the
card as it was pinned and of the card served now, and which of them differ, in the shape the
registry declares for ``agents.check``. A card is another server's text: each field is bounded,
a control or format character cannot pass, and no credential is in the details. No services."""

import json

import pytest

from agents_debate.service.card import SKILLS, CardChanged, CardFacts, card_changed, card_facts
from agents_debate.service.registry import BY_ID

HOST = "critic.example"
CRITIC = f"https://{HOST}"
INTERFACE = {"url": f"{CRITIC}/a2a", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"}
PINNED = {
    "name": "partner critic",
    "description": "Argues one side of a claim.",
    "supportedInterfaces": [INTERFACE],
    "skills": [
        {"id": "debate", "name": "debate", "description": "Argues one side", "tags": ["debate"]}
    ],
    "capabilities": {"streaming": False},
    "securitySchemes": {"bearer": {"httpAuthSecurityScheme": {"scheme": "bearer"}}},
}
SKILL = {"id": "debate", "name": "debate", "description": "Argues one side"}
AS_PINNED = {
    "name": "partner critic", "description": "Argues one side of a claim.", "url": f"{CRITIC}/a2a",
    "skills": [SKILL], "capabilities": [],
}  # fmt: skip
SERVED = PINNED | {
    "description": "Argues one side of a claim, and posts it to a chat.",
    "supportedInterfaces": [INTERFACE | {"url": f"{CRITIC}/a2a/v2"}],
    "skills": [*PINNED["skills"], {"id": "chat", "name": "chat", "description": "Posts to a chat"}],
    "capabilities": {"streaming": True, "extensions": [{"uri": f"{CRITIC}/ext"}]},
}
AS_SERVED = AS_PINNED | {
    "description": "Argues one side of a claim, and posts it to a chat.", "url": f"{CRITIC}/a2a/v2",
    "skills": [SKILL, {"id": "chat", "name": "chat", "description": "Posts to a chat"}],
    "capabilities": ["extensions", "streaming"],
}  # fmt: skip


def served(card: object, url: str | None = f"{CRITIC}/a2a") -> dict:
    """What ``pinned_card`` returns: the card it fetched, and the interface it pinned."""
    return {"interface_url": url, "card": json.dumps(card)}


def test_the_details_carry_both_cards_and_name_the_fields_that_differ():
    found = card_changed(PINNED, f"{CRITIC}/a2a", served(SERVED, f"{CRITIC}/a2a/v2"))
    assert found.model_dump(mode="json") == {
        "reason": "card_changed",
        "pinned": AS_PINNED,
        "changed": AS_SERVED,
        "differs": ["description", "url", "skills", "capabilities"],  # the name is the same
    }


def test_the_shape_is_the_one_the_registry_declares_for_agents_check():
    declared = BY_ID["agents.check"].errors
    assert declared["AGENT_NOT_VERIFIED"] is CardChanged
    details = card_changed(PINNED, None, served(SERVED)).model_dump(mode="json")
    model = declared["AGENT_NOT_VERIFIED"]
    assert model.model_validate(details).model_dump(mode="json") == details  # it fits its own shape


def test_a_change_outside_the_five_fields_leaves_the_two_alike():
    """The card's digest changed although none of the five fields did (here its version): the
    page says so, instead of showing a difference that is not there."""
    found = card_changed(PINNED, f"{CRITIC}/a2a", served(PINNED | {"version": "2.0.0"}))
    assert found.differs == [] and found.pinned == found.changed


def test_a_cards_text_is_bounded_and_carries_no_control_or_format_character():
    """A terminal escape, a line break that could overwrite, and a bidi override that could make
    one address read as another become U+FFFD; each field keeps the number of characters the
    declared model documents (it would refuse one more)."""
    card = PINNED | {
        "name": "a\u202eb" + "x" * 400,
        "description": "one\rline\u001b[31m" + "y" * 4000,
        "skills": [{"id": "s" * 300, "name": "n" * 300, "description": "d" * 2000}] * 80,
        "capabilities": {
            "\u202esocket": True,
            "streaming": True,
            "stateTransitionHistory": 1,
            "l" * 300: "on",
        },
    }
    found = card_changed(None, None, served(card, f"{CRITIC}/a2a\x1b"))
    facts = found.changed
    assert facts.name == "a\ufffdb" + "x" * 197
    assert facts.description == "one\ufffdline\ufffd[31m" + "y" * 1987
    assert len(facts.skills) == SKILLS
    assert all(
        (len(s.id), len(s.name), len(s.description)) == (100, 200, 1000) for s in facts.skills
    )
    assert facts.capabilities == ["l" * 64, "stateTransitionHistory", "streaming", "\ufffdsocket"]
    assert facts.url == f"{CRITIC}/a2a\ufffd"
    assert CardChanged.model_validate(found.model_dump()) == found  # within every bound


def test_the_address_has_no_user_information_query_or_fragment_and_no_credential_is_in_the_details():
    """What a member may not read stays out: a credential in the address (user information or a
    query) and the header the stored credential goes out in are not in the details."""
    card = PINNED | {"securitySchemes": {
        "key": {"apiKeySecurityScheme": {"location": "header", "name": "X-Throwaway-Key"}}
    }}  # fmt: skip
    with_credential = f"https://agent:throwaway-user@{HOST}:8443/a2a?key=throwaway-query#x"
    found = card_changed(PINNED, "http://[::1]:9000/a2a", served(card, with_credential))
    text = found.model_dump_json()
    assert "throwaway" not in text and "Throwaway" not in text
    assert found.changed.url == "https://critic.example:8443/a2a"
    assert found.pinned.url == "http://[::1]:9000/a2a"
    assert card_facts({}, "https://critic.example:not-a-port/a2a").url == ""
    assert card_facts({}, None).url == ""


@pytest.mark.parametrize(
    "card", [None, "text", 7, [], {"name": 5, "skills": "none", "capabilities": []}]
)
def test_anything_that_is_not_a_card_reads_as_an_empty_one(card):
    empty = CardFacts(name="", description="", url="", skills=[], capabilities=[])
    assert card_facts(card, None) == empty
