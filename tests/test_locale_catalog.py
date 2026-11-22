"""The engine text catalogue (design 40 sections 3 and 5, tests 1 to 5).

1. Both files hold the same keys, no value is empty, no key starts another.
2. Each key has the same named placeholders in both languages.
3. Every literal key the code asks for exists, and every key family is whole.
4. No visible text outside the catalogue (rule A: Han characters anywhere in
   the package; rule B: English sentences handed to a transcript sink in
   ``engine/``, or to a terminal or text sink in ``faces/``, ``service/`` or ``bridges/``). Terminal progress lines
   of the engine get the reader language with display.py in Wave 4.
5. Chinese style and the glossary ban list.
"""

import ast
import re
import string
from pathlib import Path

import pytest

from agents_debate.core.state import AgentStance, DebateStage
from agents_debate.errors import CODES
from agents_debate.i18n import LANGS, catalogue
from agents_debate.service.registry import CAPS

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "agents_debate"
ALLOW = {
    line.strip()
    for line in (ROOT / "tests" / "i18n_allow.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.startswith("#")
}
HAN = re.compile(r"[㐀-鿿]")
SENTENCE = re.compile(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}")
RICH_MARKUP = re.compile(r"\[/?[a-z][a-z ]*\]")
TERMINATION_CODES = {
    "max_rounds",
    "early_stop",
    "all_muted",
    "stopped",
    "time_limit",
    "pause_limit",
}


def placeholders(text: str) -> set:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def sources():
    for path in sorted(PACKAGE.rglob("*.py")):
        yield path, ast.parse(path.read_text(encoding="utf-8"))


def call_name(node: ast.Call) -> str:
    func = node.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def test_both_files_hold_the_same_non_empty_keys_and_no_key_starts_another():
    en, zh = catalogue("en"), catalogue("zh")
    assert set(en) == set(zh)
    for lang in LANGS:
        assert all(isinstance(v, str) and v.strip() for v in catalogue(lang).values()), lang
    keys = sorted(en)
    assert not [(a, b) for a, b in zip(keys, keys[1:]) if b.startswith(a + ".")]


def test_files_are_flat_and_sorted():
    for lang in LANGS:
        assert list(catalogue(lang)) == sorted(catalogue(lang)), lang


def test_placeholders_are_named_and_equal_in_both_languages():
    en, zh = catalogue("en"), catalogue("zh")
    for key in en:
        assert "" not in placeholders(en[key]) | placeholders(zh[key]), key
        assert placeholders(en[key]) == placeholders(zh[key]), key


def test_every_literal_key_in_the_code_exists():
    en = catalogue("en")
    used = []
    for path, tree in sources():
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or call_name(node) not in {"tr", "t", "tr_n"}:
                continue
            first = node.args[0] if node.args else None
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                keys = [first.value]
                if call_name(node) == "tr_n":
                    keys = [f"{first.value}.one", f"{first.value}.other"]
                used += [(path.name, key) for key in keys]
    assert len(used) > 60
    assert [item for item in used if item[1] not in en] == []


def test_key_families_are_whole():
    en = catalogue("en")
    assert {f"transcript.stage.{stage.value}" for stage in DebateStage} <= set(en)
    assert {f"transcript.stance.{stance.value}" for stance in AgentStance} <= set(en)
    codes = set()
    for _, tree in sources():
        for node in ast.walk(tree):
            fields = [k.value for k in getattr(node, "keys", []) if isinstance(k, ast.Constant)]
            if "should_terminate" in fields:
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and key.value == "code":
                        assert isinstance(value, ast.Constant)
                        codes.add(value.value)
    assert codes == TERMINATION_CODES
    assert {f"transcript.termination.{code}" for code in codes} <= set(en)
    assert {f"error.{code}.{part}" for code in CODES for part in ("message", "hint")} <= set(en)
    assert {f"cap.{cap.id}.summary" for cap in CAPS} <= set(en)


def string_constants(tree):
    """String constants and f-string parts, without docstrings and bare strings."""
    bare = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in bare:
            yield node


def test_rule_a_no_han_character_outside_the_catalogue():
    found = []
    for path, tree in sources():
        for node in string_constants(tree):
            for line in node.value.splitlines():
                if HAN.search(line) and line.strip() not in ALLOW:
                    found.append(f"{path.relative_to(ROOT)}:{node.lineno}: {line.strip()}")
    assert found == []


TRANSCRIPT_KEYWORDS = {"content", "message", "title", "label", "hint", "text", "summary"}
TERMINAL_CALLS = {
    "print",
    "input",
    "error",
    "print_info",
    "print_warning",
    "print_error",
    "print_success",
}
TERMINAL_KEYWORDS = {"help", "description", "epilog", "title"}


def literal_text(node) -> str:
    """The fixed text of a string constant or f-string; empty for anything else."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return " ".join(part.value for part in node.values if isinstance(part, ast.Constant))
    if isinstance(node, ast.BinOp):
        return f"{literal_text(node.left)} {literal_text(node.right)}"
    return ""


def sink_sentences(path: Path, calls: set, keywords: set) -> list:
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Call):
            continue
        handed = [kw.value for kw in node.keywords if kw.arg in keywords]
        if call_name(node) in calls:
            handed += node.args
        found += [
            f"{path.name}:{node.lineno}"
            for value in handed
            if SENTENCE.search(RICH_MARKUP.sub("", literal_text(value)))
        ]
    return found


@pytest.mark.parametrize(
    ("paths", "calls", "keywords"),
    [
        (sorted((PACKAGE / "engine").glob("*.py")), {"create_message"}, TRANSCRIPT_KEYWORDS),
        (
            sorted(
                [*(PACKAGE / "faces").glob("*.py"), *(PACKAGE / "service").glob("*.py")]
                + [*(PACKAGE / "bridges").glob("*.py")]
                + [PACKAGE / f"{name}.py" for name in ("migrate", "provision", "import_archive")]
            ),
            TERMINAL_CALLS,
            TERMINAL_KEYWORDS | TRANSCRIPT_KEYWORDS,
        ),
    ],
    ids=["transcript", "faces"],
)
def test_rule_b_no_english_sentence_reaches_a_sink(paths, calls, keywords):
    assert paths, "the scanned folder moved; point the scan at it"
    assert [hit for path in paths for hit in sink_sentences(path, calls, keywords)] == []


BANNED_ZH = ("工作区", "工作空间", "召回", "人为干预", "代理人")


def test_chinese_style_and_glossary():
    for key, text in catalogue("zh").items():
        assert not re.search(r"[㐀-鿿][,;:?!()]", text), key
        assert not any(word in text for word in BANNED_ZH), key
    for key, text in catalogue("en").items():
        assert not re.search(r"\b(tenant|Space)\b", text), key
        # Ruling A2 / design 40 section 8: the host is 房主; 主持人 is the engine's moderator.
        if re.search(r"\bhost\b", text, re.I):
            assert "主持人" not in catalogue("zh")[key], key
