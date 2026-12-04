"""Word tokens and links that work for Chinese (design 40 section 6; RC-27).

The vector at the top is asserted in agents_memory too, so the two copies of
the pair rule cannot drift. The overlap figures are the worked examples of
design 40 section 6, run through the moderator's real round measure.
"""

import pytest

from agents_debate.core.state import (
    create_initial_state,
    create_message,
)
from agents_debate.citations.resources import extract_resources_from_text
from agents_debate.engine.termination import round_overlap
from agents_debate.utils.text_tokens import text_tokens


def test_shared_vector_gives_exactly_the_ten_pairs():
    assert text_tokens("化合物X在肝细胞中抑制激酶Y") == {
        "化合",
        "合物",
        "在肝",
        "肝细",
        "细胞",
        "胞中",
        "中抑",
        "抑制",
        "制激",
        "激酶",
        "x",
        "y",
    }


def test_latin_words_stay_words_and_a_lone_han_character_counts():
    assert text_tokens("Claude Code 的沙箱") == {"claude", "code", "的沙", "沙箱"}
    assert text_tokens("A 好 b") == {"a", "好", "b"}


def overlap(first: str, second: str) -> float:
    state = create_initial_state(
        topic="t", agents=[{"name": "A", "stance": "neutral", "role": "r"}], config={}
    )
    for round_number, text in ((1, first), (2, second)):
        state["current_round"] = round_number
        state["messages"].append(create_message("A", text, state))
    return round_overlap(state, 2)


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (
            "Remote work raises output because staff save commute time and focus better.",
            "Remote work raises output because staff save commute time and can focus more.",
            0.79,
        ),
        (
            "远程办公提高了产出，因为员工节省了通勤时间，也更容易专注。",
            "远程办公提升了产出，因为员工省下了通勤时间，并且更容易专注。",
            0.57,
        ),
        ("远程办公提高了产出，因为员工节省了通勤时间。", "该化合物在肝细胞中抑制激酶活性。", 0.0),
        (
            "Claude Code 的沙箱只允许 WebSearch 工具。",
            "沙箱只允许使用 WebSearch 这一个工具，Claude Code 也一样。",
            0.50,
        ),
    ],
    ids=["english-control", "reworded-chinese", "unrelated-chinese", "mixed"],
)
def test_round_overlap_matches_the_worked_examples(first, second, expected):
    assert overlap(first, second) == pytest.approx(expected, abs=0.005)


@pytest.mark.parametrize(
    ("text", "url"),
    [
        (
            "研究见 https://example.com/report。这说明远程办公有效，所以我支持该方案",
            "https://example.com/report",
        ),
        ("See https://example.com/path/page. Next", "https://example.com/path/page"),
        ("**https://example.com/a**", "https://example.com/a"),
        ("(https://example.com/q?a=1&b=2), then more", "https://example.com/q?a=1&b=2"),
    ],
)
def test_links_take_ascii_link_characters_and_drop_trailing_punctuation(text, url):
    assert [resource["url"] for resource in extract_resources_from_text(text)] == [url]
