"""The CLI's words in English and Chinese, against stored files (design 40 test 6; gate tier 2).

Eight commands run against a real AD API, agents_memory platform and Postgres, once per reader
language. Ids, user ids and times are replaced before the compare. ``--json`` output must not
change with the language. A ninth file, per language, is a started debate's ``debates show``: a
queued debate says after its status what it waits for (I-088). Rewrite the files only with
``AD_WRITE_GOLDEN=1`` and say why in the commit.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from tests.service.support import person, serving
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
GOLDEN = Path(__file__).resolve().parent / "golden" / "cli"
MISSING = "00000000-0000-0000-0000-000000000000"
COMMANDS = (
    ("1_help", ["--help"]),
    ("2_create", ["debates", "create", "Should we adopt X?", "--title", "Adopt X",
                  "--seat", "Ana:support:claude_code", "--seat", "Ben:oppose:claude_code:sonnet",
                  "--judge", "claude_code"]),
    ("3_list", ["debates", "list"]),
    ("4_show", ["debates", "show", "{id}"]),
    ("5_update", ["debates", "update", "{id}", "--title", "Adopt Y", "--rounds", "4"]),
    ("6_show_missing", ["debates", "show", MISSING]),
    ("7_delete", ["debates", "delete", "{id}", "--yes"]),
    ("8_doctor", ["doctor"]),
)  # fmt: skip
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
WHEN = re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d(:\d\d(\.\d+)?([+-]\d\d:\d\d|Z)?)?( UTC)?")
REQUEST = re.compile(r"req_[0-9a-f]+")


def run(url: str, token: str, lang: str, words: list[str]) -> tuple[int, str, str]:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": os.environ["HOME"],
        "AGENTS_DEBATE_URL": url,
        "AGENTS_MEMORY_API_KEY": token,
        "AGENTS_DEBATE_LANG": lang,
        "COLUMNS": "100",
        "PYTHON_COLORS": "0",
    }
    done = subprocess.run(
        [sys.executable, "-m", "agents_debate", *words],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
        stdin=subprocess.DEVNULL,
    )
    return done.returncode, done.stdout, done.stderr


def normal(text: str, user: str) -> str:
    text = UUID.sub("<id>", text.replace(user, "<user>"))
    return REQUEST.sub("<request>", WHEN.sub("<time>", text))


def test_eight_commands_in_both_languages_match_the_stored_files():
    with serving() as url:
        for lang in ("en", "zh"):
            who = person()
            debate_id = None
            for name, words in COMMANDS:
                words = [w.format(id=debate_id) for w in words]
                code, out, err = run(url, who.token, lang, words)
                if name == "2_create":
                    debate_id = UUID.search(out).group(0)
                got = normal(f"exit {code}\n--- stdout\n{out}--- stderr\n{err}", who.user_id)
                path = GOLDEN / lang / f"{name}.txt"
                if os.environ.get("AD_WRITE_GOLDEN") == "1":
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(got, encoding="utf-8")
                assert got == path.read_text(encoding="utf-8"), f"{lang}/{name}"


def test_json_output_does_not_change_with_the_language():
    with serving() as url:
        who = person()
        code, out, _ = run(url, who.token, "en", ["--json", *COMMANDS[1][1]])
        assert code == 0
        debate_id = UUID.search(out).group(0)
        for words in (["debates", "show", debate_id], ["debates", "show", MISSING]):
            en, zh = (run(url, who.token, lang, ["--json", *words]) for lang in ("en", "zh"))
            assert en[0] == zh[0] and normal(en[1], who.user_id) == normal(zh[1], who.user_id)
            assert en[1]
        assert '"message_zh"' in zh[1]


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_the_stored_files_are_in_their_language(lang):
    text = (GOLDEN / lang / "6_show_missing.txt").read_text(encoding="utf-8")
    assert text.startswith("exit 6\n")
    assert ("未找到" in text) == (lang == "zh")


def test_a_queued_debate_says_why_it_waits_in_both_languages():
    """I-088 (NEW-697): ``debates show`` of a started debate says, right after its status, what its
    ``waiting_for`` names. No runner runs in this stack and the workspace has a place free, so the
    debate waits for a runner; the two running places held is
    ``test_face_behaviour.py::test_a_queued_debate_says_why_it_waits_on_every_face``. ``--json``
    carries the field as the server sends it. The debate is stopped at the end."""
    with serving() as url:
        for lang in ("en", "zh"):
            who = person()
            code, out, _ = run(url, who.token, lang, [*COMMANDS[1][1], "--start"])
            assert code == 0, out
            debate_id = UUID.search(out).group(0)
            try:
                code, out, err = run(url, who.token, lang, ["debates", "show", debate_id])
                got = normal(f"exit {code}\n--- stdout\n{out}--- stderr\n{err}", who.user_id)
                path = GOLDEN / lang / "9_show_queued.txt"
                if os.environ.get("AD_WRITE_GOLDEN") == "1":
                    path.write_text(got, encoding="utf-8")
                assert got == path.read_text(encoding="utf-8"), f"{lang}/9_show_queued"
                code, out, _ = run(url, who.token, lang, ["--json", "debates", "show", debate_id])
                assert code == 0 and json.loads(out)["waiting_for"] == "runner"
            finally:
                assert run(url, who.token, lang, ["debates", "stop", debate_id, "--yes"])[0] == 0
