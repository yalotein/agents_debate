"""The CLI tree built from CAPS (design 20 section 5), with no services.

Unknown words and no command exit 2; the usage line is in the reader language; a destructive
leaf needs --yes when no terminal can ask; an API that does not answer is exit 4; the old modes
run under ``legacy``; the tree imports with the base install only.
"""

import json
import io
import os
import subprocess
import sys

import pytest

from agents_debate.faces.cli import _fail, _show, build_parser, request_fields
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


def test_delete_or_stop_without_yes_and_no_terminal_needs_confirmation():
    for word in ("delete", "stop"):
        result = cli("--json", "debates", word, "00000000-0000-0000-0000-000000000000")
        assert result.returncode == 3, word
        assert json.loads(result.stdout)["error"]["code"] == "CONFIRMATION_REQUIRED"


def test_an_api_that_does_not_answer_is_exit_4():
    result = cli("debates", "list", env={"AGENTS_MEMORY_API_KEY": "sk_am_x"})
    assert result.returncode == 4
    assert "did not answer" in result.stderr


def test_the_old_modes_are_gone():
    """Row 5.6 deleted `agents-debate legacy`; `run` replaces it."""
    result = cli("legacy", "--quick", "topic")
    assert result.returncode == 2
    assert "invalid choice: 'legacy'" in result.stderr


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


def test_an_a2a_agent_credential_is_read_from_stdin_never_from_a_flag(monkeypatch):
    parser = build_parser()
    words = ["agents", "register", "remote", "--kind", "a2a", "--card-url", "https://a.example"]
    monkeypatch.setattr("sys.stdin", io.StringIO("throwaway-credential\n"))
    ns = parser.parse_args([*words, "--credential-stdin"])
    assert request_fields(BY_ID["agents.register"], ns, parser) == {
        "name": "remote", "kind": "a2a", "card_url": "https://a.example",
        "credential": "throwaway-credential",
    }  # fmt: skip
    assert "credential" not in request_fields(BY_ID["agents.register"],
                                              parser.parse_args(words), parser)  # fmt: skip
    with pytest.raises(SystemExit):
        parser.parse_args([*words, "--credential", "on-the-command-line"])
    seat = parser.parse_args(["debates", "create", "T", "--seat", "R:oppose:a2a:remote"])
    seats = request_fields(BY_ID["debates.create"], seat, parser)["seats"]
    assert seats == [{"name": "R", "stance": "oppose", "kind": "a2a", "agent": "remote"}]


def test_other_peoples_text_reaches_the_terminal_without_control_characters(capsys):
    bad = "\x1b]52;c;cGF5bG9hZA==\x07\x1b[2K\x1b[1A\u202eInnocent"
    row = {"id": "d1", "status": "draft", "language": None, "created_at": None, "title": bad}
    _show(BY_ID["debates.list"], {"items": [row], "next_cursor": None}, "en")
    _show(BY_ID["workspaces.list"], {"workspaces": [{"name": bad}], "note": bad}, "en")
    error = {"code": "NOT_FOUND", "message": bad, "details": {"fields": [{"field": bad,
             "reason": "invalid"}]}}  # fmt: skip
    _fail({"error": error}, 404, False, "en")
    shown = capsys.readouterr()
    assert "Innocent" in shown.out and "Innocent" in shown.err
    assert not any(c in shown.out + shown.err for c in "\x1b\x07\u202e")


def test_global_flags_may_come_before_the_operator_commands():
    migrate = cli("--json", "migrate", env={"AD_MIGRATE_DSN": ""})
    assert migrate.returncode == 2 and "AD_MIGRATE_DSN" in migrate.stderr


def test_api_key_stdin_is_refused_where_stdin_carries_the_password():
    result = cli("--api-key-stdin", "keys", "create", "--label", "ci")
    assert result.returncode == 2 and "--api-key-stdin" in result.stderr.splitlines()[-2]


def test_language_auto_is_sent_as_null_so_the_topic_settles_it_again():
    parser = build_parser()
    ns = parser.parse_args(["debates", "update", "d1", "--language", "auto"])
    assert request_fields(BY_ID["debates.update"], ns, parser) == {
        "debate_id": "d1",
        "language": None,
    }
