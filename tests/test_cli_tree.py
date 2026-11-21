"""The CLI tree built from CAPS (design 20 section 5), with no services.

Unknown words and no command exit 2; the usage line is in the reader language; a destructive
leaf needs --yes when no terminal can ask; an API that does not answer is exit 4; the old modes
run under ``legacy``; the tree imports with the base install only.
"""

import json
import os
import subprocess
import sys

import pytest

from agents_debate.faces.cli import build_parser, request_fields
from agents_debate.service.registry import BY_ID
from tests.test_error_envelope import closed_port


def cli(*words: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "agents_debate", *words],
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
        env={**os.environ, "AGENTS_DEBATE_URL": f"http://127.0.0.1:{closed_port()}", **(env or {})},
    )


@pytest.mark.parametrize(
    "words",
    [[], ["debates"], ["debates", "creat", "x"], ["--quik"], ["debates", "list", "--lim", "2"]],
)
def test_unknown_words_and_no_command_exit_2(words):
    result = cli(*words)
    assert result.returncode == 2, result.stderr
    assert "Traceback" not in result.stderr


def test_the_usage_line_is_in_the_reader_language():
    result = cli("--lang", "zh", "debates", "creat", "x")
    assert result.returncode == 2
    assert "用法错误" in result.stderr and "agents-debate --help" in result.stderr


def test_delete_without_yes_and_no_terminal_needs_confirmation():
    result = cli("--json", "debates", "delete", "00000000-0000-0000-0000-000000000000")
    assert result.returncode == 3
    assert json.loads(result.stdout)["error"]["code"] == "CONFIRMATION_REQUIRED"


def test_an_api_that_does_not_answer_is_exit_4():
    result = cli("debates", "list", env={"AGENTS_MEMORY_API_KEY": "sk_am_x"})
    assert result.returncode == 4
    assert "did not answer" in result.stderr


def test_the_old_modes_run_under_legacy():
    result = cli("legacy", "--quik", "topic")
    assert result.returncode == 2
    assert "unrecognized arguments: --quik" in result.stderr


def test_the_tree_imports_without_the_server_extra():
    blocked = "import sys\nfor name in ('psycopg', 'fastapi', 'starlette', 'mcp', 'uvicorn'):\n"
    code = blocked + (
        "    sys.modules[name] = None\n"
        "from agents_debate.faces.cli import build_parser\nbuild_parser()\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_seats_split_on_the_first_three_colons_and_shorthands_fold_in(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("Background.", encoding="utf-8")
    parser = build_parser()
    ns = parser.parse_args(
        ["debates", "create", "Topic", "--brief", f"@{brief}", "--seat", "A:support:claude_code",
         "--seat", "B:oppose:claude_code:model:v2", "--judge", "claude_code", "--rounds", "3",
         "--no-web-search"]
    )  # fmt: skip
    fields = request_fields(BY_ID["debates.create"], ns, parser)
    assert fields == {
        "topic": "Topic",
        "brief": "Background.",
        "seats": [
            {"name": "A", "stance": "support", "kind": "claude_code"},
            {"name": "B", "stance": "oppose", "kind": "claude_code", "model": "model:v2"},
            {"name": "Judge", "stance": "judge", "kind": "claude_code"},
        ],
        "config": {"rounds": 3, "web_search": False},
    }
    listing = parser.parse_args(["debates", "list", "--limit", "0"])
    assert request_fields(BY_ID["debates.list"], listing, parser) == {"limit": 0}
    with pytest.raises(SystemExit) as stopped:
        request_fields(
            BY_ID["debates.create"],
            parser.parse_args(["debates", "create", "T", "--seat", "A:support"]),
            parser,
        )
    assert stopped.value.code == 2
