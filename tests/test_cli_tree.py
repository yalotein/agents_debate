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
from agents_debate.i18n import LANGS, catalogue, tr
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


def test_a_seat_s_reserved_name_is_printed_with_its_place_and_the_reason_s_text(capsys):
    """R1 fixes:ADFIX-5: a seat named as the engine names its own lines is refused by its place
    (``seats.1.name``) and by the reason ``reserved``, which the CLI words in both languages."""
    error = {
        "code": "VALIDATION_ERROR",
        "message": "Some input is invalid.",
        "details": {"fields": [{"field": "seats.1.name", "reason": "reserved"}]},
    }
    for lang in LANGS:
        assert _fail({"error": error}, 400, False, lang) == 3
        said = capsys.readouterr().err.splitlines()
        texts = catalogue(lang)
        assert said == [
            "Some input is invalid.",
            f"  seats.1.name: {texts['error.field.reserved']}",
            texts["error.VALIDATION_ERROR.hint"],
        ]
        assert "error.field" not in texts["error.field.reserved"]  # a word, not the key
    assert catalogue("en")["error.field.reserved"] != catalogue("zh")["error.field.reserved"]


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


def help_of(lang: str, *words: str) -> str:
    """The help a reader sees for one command, without its line breaks."""
    parser = build_parser(lang)
    for word in words:
        parser = parser._subparsers._group_actions[0].choices[word]
    return "".join(parser.format_help().split())


#: The fields that mean something else under another command, and the text that is their own.
OWN_TEXTS = {
    ("workspaces", "create"): ("cli.own.workspaces.create.name",),
    ("agents", "register"): ("cli.own.agents.register.name", "cli.own.agents.register.kind"),
    ("bridges", "bind"): ("cli.own.bridges.bind.name", "cli.own.bridges.bind.user_id"),
    ("debates", "say"): ("cli.own.interventions.post.kind",),
    ("members", "remove"): ("cli.own.members.remove.user_id",),
    ("seats", "assign"): ("cli.own.seats.assign.user_id",),
}


@pytest.mark.parametrize("lang", LANGS)
def test_a_flag_shows_the_text_of_its_own_command(lang):
    """I-062 (NEW-436): one field name carried one text into every command that has it. A field
    that means something else under another command now has a text of its own, and no command
    shows the text of another."""
    shown = {words: help_of(lang, *words) for words in OWN_TEXTS}
    for words, keys in OWN_TEXTS.items():
        for key in keys:
            assert "".join(tr(key, lang).split()) in shown[words], (lang, words, key)
        for others in OWN_TEXTS.values():
            for key in others:
                if key not in keys:
                    assert "".join(tr(key, lang).split()) not in shown[words], (lang, words, key)


def test_the_seat_flag_lists_every_seat_kind_the_cli_takes():
    """I-062 (NEW-436): ``a2a`` is a seat kind (``_seat`` takes it) and was left out of the help."""
    for lang in LANGS:
        for kind in ("claude_code", "codex", "connected", "a2a", "human"):
            assert kind in help_of(lang, "debates", "create") and kind in help_of(
                lang, "debates", "update"
            )


def test_a_command_own_flag_text_names_a_capability_and_one_of_its_request_fields():
    """``cli.own.<capability>.<field>`` is looked up by the capability's id and the field's name:
    a key that names neither would never be shown. The family sits beside ``cli.flag.<field>``,
    which a key holding a group's name would have started (``cli.flag.seats``)."""
    own = [key for key in catalogue("en") if key.startswith("cli.own.")]
    assert own
    for key in own:
        _, _, group, leaf, field = key.split(".")
        cap = BY_ID.get(f"{group}.{leaf}")
        assert cap is not None and cap.cli, key
        assert field in cap.req.model_fields, key


def test_show_says_why_a_queued_debate_waits_right_after_its_status_in_both_languages(capsys):
    """I-088 (NEW-697): a queued debate waits for a runner or for a running place of its workspace,
    and ``debates show`` printed ``status: queued`` for both. The line after the status names which
    one the debate's ``waiting_for`` says, in the reader's language; a debate that is not queued
    prints no such line. ``--json`` prints the field as the server sends it. The values are the
    field's two (``service/test_waiting_for``); each has its word in both languages."""
    queued = {
        "id": "d1", "title": "Adopt X", "topic": "Should we adopt X?", "status": "queued",
        "language": "en", "created_by": "u", "created_at": None, "seats": [],
    }  # fmt: skip
    for lang in LANGS:
        texts = catalogue(lang)
        line = texts["cli.line"]
        for value in ("runner", "workspace_running_cap"):
            _show(BY_ID["debates.get"], {**queued, "waiting_for": value}, lang)
            shown = capsys.readouterr().out.splitlines()
            status = shown.index(line.format(label=texts["cli.field.status"], value="queued"))
            assert shown[status + 1] == line.format(
                label=texts["cli.field.waiting_for"], value=texts[f"cli.waiting_for.{value}"]
            ), (lang, value)  # fmt: skip
        _show(BY_ID["debates.get"], {**queued, "status": "running", "waiting_for": None}, lang)
        assert texts["cli.field.waiting_for"] not in capsys.readouterr().out
    assert (
        catalogue("en")["cli.waiting_for.workspace_running_cap"]
        != catalogue("zh")["cli.waiting_for.workspace_running_cap"]
    )
