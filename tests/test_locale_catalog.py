"""The engine text catalogue (design 40 sections 3 and 5, tests 1 to 5).

1. Each language's files (``<lang>.json``, ``<lang>.cli.json``, ``<lang>.record.json``, split
   by area) hold the same keys between the languages; a key is in one file of a language only,
   every file is flat and sorted, no value is empty and no key starts another.
2. Each key has the same named placeholders in both languages.
3. Every literal key the code asks for exists, and every key family is whole.
4. No visible text outside the catalogue (rule A: Han characters anywhere in
   the package; rule B: English sentences handed to a transcript sink in
   ``engine/``, or to a terminal or text sink in ``faces/``, ``service/`` or ``bridges/``). Terminal progress lines
   of the engine get the reader language with display.py in Wave 4.
5. Chinese style and the glossary ban list.
"""

import ast
import json
import re
import string
from pathlib import Path

import pytest

from agents_debate.core.state import AgentStance, DebateStage
from agents_debate.errors import CODES
from agents_debate.i18n import LANGS, LOCALES_DIR, catalogue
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


def files(lang: str) -> dict[str, dict]:
    """The language's catalogue files by area: the file's name and its flat table."""
    return {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(LOCALES_DIR.glob(f"{lang}*.json"))
    }


def test_each_key_is_in_one_file_of_its_language_and_every_file_is_sorted():
    """The catalogue is split by area under the size rule (ADFIX-6): a key that drifts into a
    second file of its language would be read from whichever file sorts last."""
    for lang in LANGS:
        seen: set[str] = set()
        names = [name for name in files(lang)]
        assert names == [f"{lang}.cli.json", f"{lang}.json", f"{lang}.record.json"]
        for name, table in files(lang).items():
            assert list(table) == sorted(table), name
            assert all(isinstance(text, str) for text in table.values()), name  # flat
            assert not seen & set(table), name
            seen |= set(table)
        assert seen == set(catalogue(lang)), lang


def test_the_api_doc_names_the_catalogue_files_as_they_are():
    """docs/api.md said the texts live in ``en.json`` and ``zh.json`` alone (R2 lenses:TRUTH-3):
    the reader merges every catalogue file of a language, three by area today."""
    areas = {name.split(".", 1)[1] for lang in LANGS for name in files(lang)}
    doc = (ROOT / "docs" / "api.md").read_text(encoding="utf-8")
    assert set(re.findall(r"`<lang>\.([a-z.]+)`", doc)) == areas


def test_a_key_in_two_files_of_a_language_is_refused(tmp_path, monkeypatch):
    (tmp_path / "en.json").write_text('{"a": "one"}', encoding="utf-8")
    (tmp_path / "en.cli.json").write_text('{"a": "twice"}', encoding="utf-8")
    monkeypatch.setattr("agents_debate.i18n.LOCALES_DIR", tmp_path)
    catalogue.cache_clear()
    try:
        with pytest.raises(ValueError, match="in two en catalogue files"):
            catalogue("en")
    finally:
        catalogue.cache_clear()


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


#: Words of the glossary (design 40 section 8) a Chinese value is held to (I-062). Each row: how
#: the English text names the thing, the glossary's word for it, and what may never stand in for
#: that word while the English names it. ``NAMED`` are the rows whose English word names the one
#: thing in every text of this catalogue: the Chinese text then carries the glossary's word.
GLOSSARY = {
    "agent": (r"\bagents?\b", "智能体", (r"代理",)),
    "recall": (r"\brecall(?:s|ed|ing)?\b", "回溯", ("取回", "召回")),
    "parent": (r"\bparents?\b", "上一场辩论", ("上级辩论",)),
    "turn": (r"\bturns?\b", "回合", ("轮次",)),
    "claim": (r"\bclaims?\b", "主张", ("论点",)),
    "runner": (r"\brunner\b", "运行器", (r"(?<![\w-])runner(?![\w:：-])",)),  # prose, never a name
}
NAMED = {"agent", "recall", "parent"}
#: The product's own names: they hold the word "agent" without naming one.
PRODUCT = re.compile(r"agents[-_]debat\w*|agents[-_]memory", re.I)


def glossary_errors(en: dict, zh: dict) -> list[str]:
    """Where a Chinese value puts a stand-in for a glossary word its English names, or, for a
    ``NAMED`` term, names the thing without the glossary's word."""
    found = []
    for key, text in zh.items():
        english = PRODUCT.sub(" ", en[key])
        for term, (names, word, stand_ins) in GLOSSARY.items():
            if not re.search(names, english, re.I):
                continue
            found += [
                f"{key}: {found_word[0]} stands in for {word}"
                for found_word in (re.search(s, text) for s in stand_ins)
                if found_word
            ]
            if term in NAMED and word not in text:
                found.append(f"{key}: {term} is {word}, which this text does not say")
    return found


def test_chinese_values_keep_the_glossary_words():
    assert glossary_errors(catalogue("en"), catalogue("zh")) == []


def test_the_glossary_rule_catches_a_stand_in_and_a_missing_word():
    """The rule itself: each stand-in fails and a missing word fails when the English names the
    thing; a product name, another sense of the English word and a name holding the word do not."""
    en, zh = dict(catalogue("en")), dict(catalogue("zh"))
    for english, chinese, caught in (
        ("The registered agent", "已注册的代理", "代理 stands in for 智能体"),
        (
            "The runner's registered agent",
            "已注册的智能体 CLI（本 runner）",
            "runner stands in for 运行器",
        ),
        ("The registered agent", "已注册的 X", "agent is 智能体"),
        ("its parent and recalls", "其上级辩论，并回溯", "上级辩论 stands in for 上一场辩论"),
        ("its parent and recalls", "其上一场辩论，并取回", "取回 stands in for 回溯"),
        ("the next turn of the claim ledger", "主张账本的下一个轮次", "轮次 stands in for 回合"),
        ("the claim ledger", "论点账本", "论点 stands in for 主张"),
    ):
        en["probe"], zh["probe"] = english, chinese
        found = glossary_errors(en, zh)
        assert any(message.startswith(f"probe: {caught}") for message in found), (english, chinese)
    for english, chinese in (
        ("Run agents-debate with AD_RUNNER_DSN", "用 AD_RUNNER_DSN 运行 agents-debate"),
        ("runner: error: --with-runner", "runner：错误：--with-runner"),
        ("The debate topic", "辩题"),  # the glossary's own word for topic holds no 辩论
        ("requires two complete rounds", "需要两个完整轮次"),  # a round is not a turn
    ):
        en["probe"], zh["probe"] = english, chinese
        assert glossary_errors(en, zh) == [], (english, chinese)


def test_the_record_s_blind_spot_and_state_words_are_the_web_s():
    """R3 lenses:TRUTH-3-4: the record (the Markdown export and the CLI) worded three blind-spot
    sources and the unanswered state in Chinese as the web app and the Chinese guide never do
    (裁判备注, 未回应的反驳, 未经检验的主张). One thing has one word in both catalogues, in both
    languages: the five blind-spot sources, and the states as the memory section names them."""
    web = ROOT / "web" / "src" / "locales"
    for lang in LANGS:
        mine = catalogue(lang)
        theirs = json.loads((web / f"{lang}.report.json").read_text(encoding="utf-8"))
        for kind in (
            "unanswered_attack",
            "unanswered_question",
            "unexamined_claim",
            "judge_note",
            "room_flag",
        ):
            assert mine[f"result.md.spot.{kind}"] == theirs[f"report.spot_{kind}"], (lang, kind)
        for state in ("agreed", "contested", "conceded", "open"):
            assert mine[f"result.md.state.{state}"] == theirs[f"memory.status_{state}"], (
                lang,
                state,
            )
        # The unanswered state is a list's name in both: the attacks nobody answered.
        assert mine["result.md.state.unanswered"] == theirs["memory.group_unanswered"], lang
