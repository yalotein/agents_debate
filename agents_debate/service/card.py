"""What a person needs to decide whether to trust a changed Agent Card (I-041, NEW-364).

``agents.check`` answers 409 ``AGENT_NOT_VERIFIED`` with :class:`CardChanged` as ``details``:
the card as it was pinned, the card served now and the fields that differ. The capability
declares the model in the registry, so HTTP, the CLI and MCP return the same facts, and the web
page lists them beside each other before an owner accepts the card.

A card is another server's text. Each field is bounded, a control or format character (a
terminal escape, a bidi override) becomes U+FFFD, and nothing a member may not read is in the
details: no credential, wherever the card hides it (user information or a query in an address,
or the header the stored credential goes out in).
"""

from __future__ import annotations

import json
import unicodedata
from typing import Annotated, Literal, get_args
from urllib.parse import urlsplit

from pydantic import Field

from .debates import Strict, Text

#: How much of a card's text the details of a refusal carry: the code clips to each of these,
#: and each is the bound the model documents.
NAME_CHARS, DESCRIPTION_CHARS, URL_CHARS = 200, 2000, 2048
SKILL_ID_CHARS, SKILL_CHARS, CAPABILITY_CHARS = 100, 1000, 64
SKILLS, CAPABILITIES = 50, 20
CardField = Literal["name", "description", "url", "skills", "capabilities"]
FIELDS: tuple[CardField, ...] = get_args(CardField)


class CardSkill(Strict):
    id: Text = Field(max_length=SKILL_ID_CHARS)
    name: Text = Field(max_length=NAME_CHARS)
    description: Text = Field(max_length=SKILL_CHARS)


class CardFacts(Strict):
    """What a person compares before trusting a card: five fields of an Agent Card, each bounded
    and none a credential. ``url`` is where its turns go, without user information, query or
    fragment; ``capabilities`` names what the card's ``capabilities`` says the agent has."""

    name: Text = Field(max_length=NAME_CHARS)
    description: Text = Field(max_length=DESCRIPTION_CHARS)
    url: str = Field(max_length=URL_CHARS)
    skills: list[CardSkill] = Field(max_length=SKILLS)
    capabilities: list[Annotated[str, Field(max_length=CAPABILITY_CHARS)]] = Field(
        max_length=CAPABILITIES
    )


class CardChanged(Strict):
    """``details`` of ``AGENT_NOT_VERIFIED`` when a check finds a card changed since it was
    pinned: the card as it was pinned, the card served now, and the fields that differ."""

    reason: Literal["card_changed"] = "card_changed"
    pinned: CardFacts
    changed: CardFacts
    differs: list[CardField]


def _plain(text: object, limit: int) -> str:
    """A card's text as the details carry it: a string (anything else is empty) with at most
    ``limit`` characters, its control and format characters U+FFFD except newline and tab, as
    the CLI's ``_clean``. A terminal escape or a bidi override must not reach a person who
    decides whether to trust the card."""
    if not isinstance(text, str):
        return ""
    return "".join(
        "\ufffd" if c not in "\t\n" and unicodedata.category(c) in ("Cc", "Cf") else c for c in text
    )[:limit]


def _address(url: str | None) -> str:
    """Where an agent's turns go, without what may hold a credential: no user information, no
    query, no fragment (``doctor.public_memory_url`` publishes none either)."""
    try:
        parts = urlsplit(url or "")
        host, port = parts.hostname or "", f":{parts.port}" if parts.port else ""
    except ValueError:  # a port that is not one
        return ""
    if not host:
        return ""
    host = f"[{host}]" if ":" in host else host  # an IPv6 host is written in brackets
    return _plain(f"{parts.scheme}://{host}{port}{parts.path}", URL_CHARS)


def card_facts(card: object, url: str | None) -> CardFacts:
    """The five fields of ``card``, as its server served it or as the store keeps it. Anything
    that is not a card, or a field that is not of its kind, reads as empty."""
    card = card if isinstance(card, dict) else {}
    listed = card.get("skills")
    skills = [s for s in listed if isinstance(s, dict)][:SKILLS] if isinstance(listed, list) else []
    said = card.get("capabilities")
    names = (
        sorted(_plain(k, CAPABILITY_CHARS) for k, v in said.items() if v)[
            :CAPABILITIES
        ]  # what the card says
        if isinstance(said, dict)
        else []
    )
    return CardFacts(
        name=_plain(card.get("name"), NAME_CHARS),
        description=_plain(card.get("description"), DESCRIPTION_CHARS),
        url=_address(url),
        skills=[
            CardSkill(
                id=_plain(s.get("id"), SKILL_ID_CHARS),
                name=_plain(s.get("name"), NAME_CHARS),
                description=_plain(s.get("description"), SKILL_CHARS),
            )
            for s in skills
        ],
        capabilities=names,
    )


def card_changed(pinned: object, pinned_url: str | None, found: dict) -> CardChanged:
    """The details of the refusal of a changed card: the card as it was pinned (the store's
    ``card`` and ``interface_url``) against the card served now (what ``agents.pinned_card``
    returned), and the fields that differ."""
    before = card_facts(pinned, pinned_url)
    now = card_facts(json.loads(found["card"]), found["interface_url"])
    return CardChanged(
        pinned=before,
        changed=now,
        differs=[f for f in FIELDS if getattr(before, f) != getattr(now, f)],
    )
