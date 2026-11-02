"""Structural regression checks for the bilingual Streamlit text catalog."""

from __future__ import annotations

import ast
from pathlib import Path
from string import Formatter

GUI_SOURCE = Path(__file__).resolve().parents[1] / "gui" / "app.py"


def _load_language_catalogs() -> dict[str, dict[str, str]]:
    tree = ast.parse(GUI_SOURCE.read_text(encoding="utf-8"))
    assignment = next(
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "LANGUAGES" for target in node.targets
        )
    )
    return ast.literal_eval(assignment.value)


LANGUAGES = _load_language_catalogs()


def _format_fields(value: str) -> set[str]:
    return {field for _, field, _, _ in Formatter().parse(value) if field is not None}


def test_english_and_chinese_catalogs_have_identical_keys():
    chinese = set(LANGUAGES["中文"])
    english = set(LANGUAGES["English"])
    assert chinese == english


def test_bilingual_format_placeholders_match():
    chinese = LANGUAGES["中文"]
    english = LANGUAGES["English"]
    for key in sorted(chinese):
        assert _format_fields(chinese[key]) == _format_fields(english[key]), key


def test_literal_translation_lookups_exist_in_both_catalogs():
    tree = ast.parse(GUI_SOURCE.read_text(encoding="utf-8"))
    referenced: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name):
            function_name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            function_name = node.func.attr
        else:
            continue
        argument_index = 1 if function_name == "get_text" else 0 if function_name == "t" else None
        if argument_index is None or len(node.args) <= argument_index:
            continue
        argument = node.args[argument_index]
        if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
            referenced.add(argument.value)

    missing_chinese = referenced - set(LANGUAGES["中文"])
    missing_english = referenced - set(LANGUAGES["English"])
    assert not missing_chinese
    assert not missing_english
