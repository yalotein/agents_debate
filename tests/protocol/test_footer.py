"""Speech contract v2 (design 11 section 3; plan row 7.1, RC-17).

A speech is prose plus one fenced JSON footer. The parser reads only the last block with
nothing after it, checks it against ``speech-footer/2`` and fails the whole footer on any
miss. A speech whose footer is missing or broken is kept and marked, never failed, and the
seat's next instruction repeats the format with one fixed code. A person is never asked for
JSON.
"""

import hashlib
import json

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.state import create_initial_state
from agents_debate.engine.speaker import create_agent_node
from agents_debate.protocol.footer import FENCE, FOOTER_BYTES, FOOTER_FORMAT, parse_speech
from agents_debate.providers.base import AgentResult
from agents_debate.providers.offered import OfferedProvider

GOOD = {
    "position": "Shorter weeks pay off for knowledge work.",
    "confidence": 0.7,
    "claims": [{"text": "Output per hour rose in the pilot.", "sources": [1]}],
    "replies": [{"claim": "B2", "move": "rebut", "text": "The cost figure is a one-off."}],
    "answers": [{"question": "Q1", "text": "Yes, the pilot ran six months."}],
    "open_questions": [{"text": "Does it hold for shift work?", "to": "C", "claim": None}],
    "would_change_my_mind": "A pilot with falling output.",
    "sources": [{"url": "https://example.org/pilot", "title": "Pilot report"}],
}
PROSE = "I support the four-day week.\n\nThe pilot data is clear."


def speech(footer, prose=PROSE, after=""):
    body = footer if isinstance(footer, str) else json.dumps(footer)
    return f"{prose}\n\n{FENCE}\n{body}\n```{after}"


def test_a_good_footer_is_read_and_stripped_from_the_prose():
    parsed = parse_speech(speech(GOOD, after="\n  \n"))
    assert (parsed.prose, parsed.parse, parsed.code) == (PROSE, "ok", None)
    assert parsed.footer == GOOD


def test_only_the_required_keys_are_enough_and_unset_keys_stay_unset():
    parsed = parse_speech(speech({"position": "No.", "claims": [], "replies": []}))
    assert parsed.footer == {"position": "No.", "claims": [], "replies": []}


def test_no_block_is_absent_and_the_whole_text_is_the_prose():
    parsed = parse_speech("Just prose.\n")
    assert (parsed.prose, parsed.footer, parsed.parse, parsed.code) == (
        "Just prose.",
        None,
        "absent",
        "FOOTER_MISSING",
    )


def test_a_footer_followed_by_text_is_not_a_footer():
    text = speech(GOOD, after="\nOne more thought.")
    parsed = parse_speech(text)
    assert (parsed.parse, parsed.code, parsed.prose) == ("absent", "FOOTER_MISSING", text.strip())


def test_the_last_block_counts():
    text = f"Earlier example:\n{FENCE}\n{{}}\n```\n" + speech(GOOD)
    parsed = parse_speech(text)
    assert parsed.parse == "ok" and parsed.prose.endswith(PROSE)


def test_a_block_that_is_not_json_fails():
    parsed = parse_speech(speech('{"position": "x", claims: []}'))
    assert (parsed.prose, parsed.footer, parsed.parse, parsed.code) == (
        PROSE,
        None,
        "failed",
        "FOOTER_NOT_JSON",
    )


def test_a_footer_over_16_kib_fails_before_it_is_read():
    big = {**GOOD, "would_change_my_mind": "x" * (FOOTER_BYTES + 1)}
    assert parse_speech(speech(big)).code == "FOOTER_TOO_LARGE"


@pytest.mark.parametrize(
    "change",
    [
        {"claims": [{"text": "c"}] * 9},  # 9 claims
        {"extra": 1},  # a key the schema does not know
        {"replies": [{"claim": "Z1", "move": "rebut", "text": "t"}]},  # not a label
        {"replies": [{"claim": "B2", "move": "agree", "text": "t"}]},  # not a move
        {"answers": [{"question": "Q0", "text": "t"}]},
        {"claims": [{"text": "c", "label": "A1"}]},  # an agent never labels its own claim
        {"claims": [{"text": ""}]},
        {"claims": [{"text": "x" * 601}]},
        {"confidence": 1.5},
        {"confidence": True},
        {"confidence": None},
        {"position": 3},
        {"sources": [{"url": "javascript:alert(1)"}]},
        # An address is one line with no space in it (ADFIX-1): in a Markdown export, what follows
        # a space or a line break inside an address could be read as a second link, with another
        # address, and the footer used to take both.
        {"sources": [{"url": "https://example.org/a) [Read](javascript:alert(1)", "title": "R"}]},
        {"sources": [{"url": "https://example.org/a\n[Read](javascript:alert(1)", "title": "R"}]},
        {"sources": [{"url": "https://example.org/pilot\t"}]},
        {"claims": [{"text": "c", "sources": [0]}]},
        {"open_questions": [{"text": "q", "to": "seat B"}]},
    ],
)
def test_any_schema_miss_fails_the_whole_footer(change):
    parsed = parse_speech(speech({**GOOD, **change}))
    assert (parsed.footer, parsed.parse, parsed.code) == (None, "failed", "FOOTER_SCHEMA")


def test_an_address_is_one_line_and_may_hold_anything_but_whitespace():
    """ADFIX-1: the rule is the absence of whitespace, not a list of characters; parentheses and
    brackets an address may legitimately hold still pass, and the exports write them encoded."""
    for url in (
        "https://en.wikipedia.org/wiki/A_(b)",
        "https://example.org/[x]",
        "https://e.org/q?a=1&b=2",
    ):
        parsed = parse_speech(speech({**GOOD, "sources": [{"url": url, "title": "T"}]}))
        assert parsed.parse == "ok", url
        assert parsed.footer["sources"][0]["url"] == url


def test_a_persons_submitted_sources_take_the_same_rule_for_an_address():
    """The same pattern on ``turns.submit``: a source address is one line with no space in it."""
    from pydantic import ValidationError

    from agents_debate.service import turns

    fields = {
        "turn_id": "00000000-0000-0000-0000-000000000001",
        "turn_token": "tok",
        "text": "A speech.",
    }
    turns.SubmitRequest(**fields, sources=["https://example.org/a_(b)"])  # addresses, as text
    for url in (
        "https://example.org/a) [Read](javascript:alert(1)",
        "https://example.org/a\n",
        "javascript:alert(1)",
    ):
        with pytest.raises(ValidationError):
            turns.SubmitRequest(**fields, sources=[url])


def test_a_missing_required_key_fails():
    footer = {k: v for k, v in GOOD.items() if k != "replies"}
    assert parse_speech(speech(footer)).code == "FOOTER_SCHEMA"


def test_a_well_formed_label_nobody_made_passes_the_parser():
    # Whether B7 exists is the ledger's question (rule 4: dropped and counted there).
    footer = {**GOOD, "replies": [{"claim": "B7", "move": "concede", "text": "Fair."}]}
    assert parse_speech(speech(footer)).parse == "ok"


def test_the_example_in_the_format_text_is_a_valid_footer():
    example = FOOTER_FORMAT[FOOTER_FORMAT.rindex(FENCE) :]
    assert parse_speech("Prose.\n" + example).parse == "ok"


class Scripted:
    """A provider that answers each call with the next scripted speech."""

    def __init__(self, *answers, kind=None):
        self.answers, self.calls = list(answers), []
        if kind:
            self.kind = kind

    def call_agent(self, instruction, system_prompt=None, **_kwargs):
        self.calls.append(instruction)
        return AgentResult(True, self.answers.pop(0), [], {})


def run_turns(provider, n):
    agent = ProviderAgent(name="Ada", persona="Economist", provider=provider, stance="support")
    state = create_initial_state("A four-day week?", [{"name": "Ada", "stance": "support"}], {})
    state["current_round"] = 1
    node = create_agent_node(agent)
    for _ in range(n):
        state.update(node(state).update)
    return state


def test_a_broken_footer_is_kept_marked_and_reminded_once_by_code():
    broken = speech('{"position": "x", "claims": [], "replies": [], "mood": "sure"}')
    provider = Scripted(broken, speech(GOOD), speech(GOOD))
    state = run_turns(provider, 3)
    first, second, _third = [m for m in state["messages"] if m["agent_name"] == "Ada"]
    assert first["content"] == PROSE and "speech_failed" not in first["metadata"]
    assert first["metadata"]["ledger_parse"] == "failed"
    assert first["metadata"]["footer_code"] == "FOOTER_SCHEMA" and "footer" not in first["metadata"]
    assert first["metadata"]["content_sha256"] == hashlib.sha256(broken.encode()).hexdigest()
    assert state["agents"]["Ada"]["consecutive_failures"] == 0  # the breaker does not count it
    assert second["metadata"]["footer"] == GOOD and "footer_code" not in second["metadata"]
    reminders = ["could not be read (FOOTER_SCHEMA)" in call for call in provider.calls]
    assert reminders == [False, True, False]
    assert '"mood"' not in provider.calls[1]  # the agent's broken text is never echoed back
    assert all("## Speech footer - REQUIRED" in call for call in provider.calls)


def test_the_history_holds_the_prose_and_not_the_footer():
    provider = Scripted(speech(GOOD), speech(GOOD))
    run_turns(provider, 2)
    assert PROSE.splitlines()[-1] in provider.calls[1]
    assert GOOD["position"] not in provider.calls[1]
    # The claim comes back once, as a ledger row (row 7.2), never as the raw footer.
    assert provider.calls[1].count("Output per hour rose") == 1
    assert "A1 [open] seat A, round 1: Output per hour rose" in provider.calls[1]


def test_a_person_is_never_asked_for_json_or_reminded():
    provider = OfferedProvider("human")
    answers = iter(["My view, in plain words.", "Still my view."])
    sent = []

    def offer(_kind, instruction, _system):
        sent.append(instruction)
        return AgentResult(True, next(answers), [], {})

    provider.offer = offer
    state = run_turns(provider, 2)
    spoken = [m for m in state["messages"] if m["agent_name"] == "Ada"]
    assert [m["metadata"]["ledger_parse"] for m in spoken] == ["absent", "absent"]
    assert not any(FENCE in i or "footer" in i.lower() for i in sent)


def test_control_characters_are_removed_and_a_text_left_empty_fails():
    """W7-04: the database refuses NUL, so one in a footer failed the store write and the debate."""
    dirty = {**GOOD, "position": "Yes\u0000.", "claims": [{"text": "a\u0000b\u001b\u0085\tc\n"}]}
    parsed = parse_speech(speech(dirty, prose="Pro\u0000se.\u0007"))
    assert parsed.parse == "ok" and parsed.prose == "Prose."
    assert parsed.footer["position"] == "Yes." and parsed.footer["claims"][0]["text"] == "ab\tc\n"
    assert "\\u0000" not in json.dumps(parsed.footer)
    empty = parse_speech(speech({**GOOD, "claims": [{"text": "\u0000"}]}))
    assert (empty.parse, empty.code) == ("failed", "FOOTER_SCHEMA")


def test_a_person_is_not_told_what_a_footer_must_hold():
    """W7-11: a person writes no footer, so the stage asks it for nothing in one."""
    provider = OfferedProvider("human")
    sent = []

    def offer(_kind, instruction, _system):
        sent.append(instruction)
        return AgentResult(True, "My view.", [], {})

    provider.offer = offer
    agent = ProviderAgent(name="Ada", persona="Economist", provider=provider, stance="support")
    state = create_initial_state("A four-day week?", [{"name": "Ada", "stance": "support"}], {})
    for stage in ("opening", "cross_exam", "rebuttal", "closing"):
        state["current_stage"], state["current_round"] = stage, 1
        create_agent_node(agent)(state)
    assert len(sent) == 4 and not any("footer" in i.lower() for i in sent)


def test_a_footer_with_no_prose_is_a_failed_empty_speech_and_stays_out_of_the_ledger():
    """F47: a valid footer alone is no speech; the breaker counts it like an empty CLI result."""
    state = run_turns(Scripted(speech(GOOD, prose=""), speech(GOOD, prose=" \n")), 2)
    spoken = [m for m in state["messages"] if m["agent_name"] == "Ada"]
    assert [m["metadata"].get("error_code") for m in spoken] == ["EMPTY_SPEECH"] * 2
    assert all(m["metadata"]["speech_failed"] and "footer" not in m["metadata"] for m in spoken)
    assert state["agents"]["Ada"]["consecutive_failures"] == 2
    assert not state.get("ledger")
