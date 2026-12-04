"""Speech contract v2 (``speech/2``, design 11 section 3): prose, then one fenced JSON footer.

The footer is untrusted agent output, read strictly by code. A footer that is missing, not JSON,
off the schema or too large is kept out of the ledger and marked with one fixed code; the speech
itself stands, and is never a failed speech because of its footer.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

FOOTER_BYTES = 16 * 1024
FENCE = "```json"
#: ``ledger_parse`` of a speech: its footer was read, there was none, or it was broken.
PARSED, ABSENT, FAILED = "ok", "absent", "failed"
#: C0 and C1 control characters but tab and newline: removed from every speech text (design 11
#: section 11). The database refuses NUL, so one would fail the store write and the debate.
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")

Text = Annotated[str, Field(min_length=1, max_length=600)]
Label = Annotated[str, Field(pattern=r"^[A-H][1-9][0-9]?$")]
Refs = Annotated[list[Annotated[int, Field(ge=1)]], Field(max_length=4)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Claim(_Strict):
    text: Text
    sources: Refs = []


class Reply(_Strict):
    claim: Label
    move: Literal["rebut", "concede", "clarify"]
    text: Text
    sources: Refs = []


class Answer(_Strict):
    question: Annotated[str, Field(pattern=r"^Q[1-9][0-9]{0,2}$")]
    text: Text


class OpenQuestion(_Strict):
    text: Text
    to: Optional[Annotated[str, Field(pattern=r"^[A-H]$")]] = None
    claim: Optional[Label] = None


class Source(_Strict):
    # One line with no space in it: an address with a space or a line break in it could not be
    # told from what follows it where a viewer reads it (ADFIX-1).
    url: Annotated[str, Field(max_length=2048, pattern=r"^https?://\S+$")]
    title: Annotated[str, Field(max_length=200)] = ""


class Footer(_Strict):
    """``speech-footer/2``. ``sources`` inside a claim or reply are 1-based positions in
    the footer's own ``sources`` list."""

    position: Annotated[str, Field(min_length=1, max_length=300)]
    confidence: Annotated[float, Field(ge=0, le=1)] = None  # type: ignore[assignment]
    claims: Annotated[list[Claim], Field(max_length=8)]
    replies: Annotated[list[Reply], Field(max_length=8)]
    answers: Annotated[list[Answer], Field(max_length=5)] = []
    open_questions: Annotated[list[OpenQuestion], Field(max_length=5)] = []
    would_change_my_mind: Annotated[str, Field(max_length=600)] = ""
    sources: Annotated[list[Source], Field(max_length=12)] = []


@dataclass(frozen=True)
class Speech:
    prose: str  # what people see and what is stored as the speech text
    footer: Optional[dict[str, Any]]  # the footer as sent, only when it parsed
    parse: str  # PARSED, ABSENT or FAILED
    code: Optional[str]  # FOOTER_MISSING, FOOTER_NOT_JSON, FOOTER_SCHEMA, FOOTER_TOO_LARGE


def parse_speech(text: str) -> Speech:
    """Split a speech into its prose and its footer: the last fenced ``json`` block, with
    only blank space after it. Any miss fails the whole footer; nothing of it is used."""
    body = CONTROL.sub("", text).rstrip()
    start = body.rfind(FENCE)
    inner = body[start + len(FENCE) :] if start >= 0 else ""
    if start < 0 or len(inner) < 3 or not inner.endswith("```"):
        return Speech(body.strip(), None, ABSENT, "FOOTER_MISSING")
    prose, raw = body[:start].strip(), inner[:-3]
    if len(raw.encode()) > FOOTER_BYTES:
        return Speech(prose, None, FAILED, "FOOTER_TOO_LARGE")
    try:
        data = json.loads(raw)
    except ValueError:
        return Speech(prose, None, FAILED, "FOOTER_NOT_JSON")
    try:  # a text left empty once its control characters are gone fails min_length
        footer = Footer.model_validate(_clean(data))
    except ValidationError:
        return Speech(prose, None, FAILED, "FOOTER_SCHEMA")
    return Speech(prose, footer.model_dump(exclude_unset=True), PARSED, None)


def _clean(value: Any) -> Any:
    """Every string in the parsed footer without control characters (JSON escapes them)."""
    if isinstance(value, str):
        return CONTROL.sub("", value)
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return value


#: How a debater is told to end each speech; the hub reads this block, people never see it.
FOOTER_FORMAT = """## Speech footer - REQUIRED

End your speech with one fenced json block and nothing after it. Code reads it; people see only
the prose above it. Keys (JSON, no comments; position, claims and replies are required):
- "position": your position in one sentence (at most 300 characters).
- "confidence": a number from 0 to 1.
- "claims": your new claims in this speech, at most 8, each {"text", "sources"}. Do not label
  them: the hub gives each claim a label (your seat letter and a number, like A1).
- "replies": at most 8, each {"claim": a label like B2, "move": "rebut", "concede" or
  "clarify", "text", "sources"}. Use only claim labels the hub showed you; never make one up.
- "answers": at most 5, each {"question": a label like Q3, "text"}.
- "open_questions": at most 5, each {"text", "to": a seat letter or null, "claim": a label or null}.
- "would_change_my_mind": what evidence would change your position.
- "sources": at most 12, each {"url": "https://...", "title"}. A "sources" list inside a claim
  or reply holds 1-based positions in this list. Only real sources you could reach.
Every text is at most 600 characters. Leave a list empty when nothing fits it.

```json
{"position": "...", "confidence": 0.6,
 "claims": [{"text": "...", "sources": [1]}],
 "replies": [], "answers": [], "open_questions": [],
 "would_change_my_mind": "...",
 "sources": [{"url": "https://example.org/report", "title": "..."}]}
```"""

#: The one line outside the fence when a seat's last footer was not read (design 11 section 3).
FOOTER_REMINDER = (
    "Your last speech footer could not be read ({code}). End this speech with the footer"
    " exactly as described above."
)
