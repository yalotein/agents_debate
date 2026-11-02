"""Structured prompt parsing/formatting contracts."""

import pytest

from agents_debate.prompts.structured import (
    MAX_STRUCTURED_NESTING,
    MAX_STRUCTURED_RESPONSE_CHARS,
    format_structured_output,
    get_structured_prompt,
    parse_structured_response,
)


@pytest.mark.parametrize(
    ("format_type", "body"),
    [
        ("json", '{"conclusion": {"statement": "yes"}}'),
        ("yaml", 'conclusion:\n  statement: "yes"'),
        ("toml", '[conclusion]\nstatement = "yes"'),
    ],
)
def test_parser_accepts_object_roots(format_type, body):
    assert parse_structured_response(body, format_type) == {"conclusion": {"statement": "yes"}}


@pytest.mark.parametrize(
    ("format_type", "body"),
    [
        ("json", '["not", "an", "object"]'),
        ("yaml", "null"),
    ],
)
def test_parser_rejects_non_object_roots(format_type, body):
    assert parse_structured_response(body, format_type) is None


def test_parser_rejects_malformed_json(capsys):
    assert parse_structured_response("{invalid", "json") is None
    assert "Failed to parse structured response" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("format_type", "response"),
    [
        (
            "json",
            'Here is the result:\n```json\n{"conclusion":{"statement":"yes"}}\n```\nDone.',
        ),
        (
            "yaml",
            'Example only:\n```text\nnot the answer\n```\nFinal:\n```yaml\nconclusion:\n  statement: "yes"\n```',
        ),
    ],
)
def test_parser_selects_structured_object_from_fenced_response(format_type, response):
    assert parse_structured_response(response, format_type) == {"conclusion": {"statement": "yes"}}


def test_yaml_parser_rejects_python_object_tags_without_execution(capsys):
    response = """```yaml
!!python/object/apply:builtins.eval ["__import__('builtins').print('UNSAFE_YAML_EXECUTED')"]
```"""

    assert parse_structured_response(response, "yaml") is None
    assert "UNSAFE_YAML_EXECUTED" not in capsys.readouterr().out


@pytest.mark.parametrize("format_type", ["json", "yaml", "toml"])
def test_parser_accepts_structures_at_the_nesting_limit(format_type):
    if format_type == "json":
        body = '{"x":' * MAX_STRUCTURED_NESTING + "0" + "}" * MAX_STRUCTURED_NESTING
    elif format_type == "yaml":
        body = "".join("  " * depth + f"k{depth}:\n" for depth in range(MAX_STRUCTURED_NESTING - 1))
        body += "  " * (MAX_STRUCTURED_NESTING - 1) + "leaf: value"
    else:
        path = ".".join(f"k{depth}" for depth in range(MAX_STRUCTURED_NESTING - 1))
        body = f"[{path}]\nleaf = 'value'"

    assert parse_structured_response(body, format_type) is not None


@pytest.mark.parametrize("format_type", ["json", "yaml", "toml"])
def test_parser_rejects_structures_over_the_nesting_limit(format_type):
    depth = MAX_STRUCTURED_NESTING + 8
    if format_type == "json":
        body = '{"x":' * depth + "0" + "}" * depth
    elif format_type == "yaml":
        body = "".join("  " * index + f"k{index}:\n" for index in range(depth))
        body += "  " * depth + "leaf: value"
    else:
        path = ".".join(f"k{index}" for index in range(depth))
        body = f"[{path}]\nleaf = 'value'"

    assert parse_structured_response(body, format_type) is None


def test_yaml_parser_rejects_recursive_aliases(capsys):
    assert parse_structured_response("root: &root\n  child: *root", "yaml") is None
    assert "Failed to parse structured response" in capsys.readouterr().out


def test_parser_rejects_oversized_response_before_parsing(capsys):
    assert parse_structured_response(" " * (MAX_STRUCTURED_RESPONSE_CHARS + 1), "json") is None
    assert "Failed to parse structured response" in capsys.readouterr().out


@pytest.mark.parametrize("format_type", ["yaml", "toml", "json"])
def test_formatter_returns_text_for_supported_formats(format_type):
    output = format_structured_output({"conclusion": {"statement": "yes"}}, format_type)
    assert isinstance(output, str)
    assert "yes" in output


@pytest.mark.parametrize(
    ("stage", "stage_text"),
    [
        ("opening", "structured opening statement"),
        ("rebuttal", "structured rebuttal statement"),
        ("counter", "structured counter/rebuttal statement"),
        ("closing", "structured closing statement"),
    ],
)
def test_each_debate_stage_has_its_own_structured_guidance(stage, stage_text):
    prompt = get_structured_prompt(stage, format_type="json")

    assert "strictly follow the format" in prompt.lower()
    assert stage_text in prompt.lower()
