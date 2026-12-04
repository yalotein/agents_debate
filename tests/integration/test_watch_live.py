"""``agents-debate debates watch ID [--from SEQ]`` against a live API (NEW-143; design 20
section 5.1). It prints each event as it arrives, other people's text made terminal-safe, exits
0 when the debate ends, and resumes after a seq (JSON lines with ``--json``); on a debate that
had already ended it stops at the newest event. Its help is in both languages. Gate tier 2 only.
"""

import json
import os
import subprocess
import sys

import httpx

from agents_debate.i18n import tr
from tests.integration.test_connected_seats import auth
from tests.service.support import serving
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [
    {"name": n, "stance": s, "kind": "claude_code"}
    for n, s in (("Ana", "support"), ("Ben", "oppose"))
]


def cli(url: str, token: str, *words: str, **kwargs):
    env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": token}
    return subprocess.Popen([sys.executable, "-m", "agents_debate", *words], env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kwargs)  # fmt: skip


def read_until(stream, word: str) -> list[str]:
    lines: list[str] = []
    while not lines or word not in lines[-1]:
        line = stream.readline()
        assert line, f"the watch ended before {word}: {lines}"
        lines.append(line.rstrip("\n"))
    return lines


def test_watch_follows_live_ends_with_the_debate_and_resumes_from_a_seq(room):
    _api, a, b, team = room
    with serving() as url:
        made = httpx.post(f"{url}/ad/v1/w/{team}/debates", headers=auth(a.token), timeout=30,
                          json={"topic": "Watch me?", "seats": SEATS, "start": True})  # fmt: skip
        assert made.status_code == 201, made.text
        debate = made.json()["id"]  # queued; no runner holds it
        watcher = cli(url, a.token, "--workspace", team, "debates", "watch", debate)
        try:
            assert read_until(watcher.stdout, "debate.queued")[0].startswith("#1 debate.created")
            said = httpx.post(f"{url}/ad/v1/w/{team}/debates/{debate}/interventions",
                              json={"text": "Look \x1b[31mhere"}, headers=auth(b.token),
                              timeout=30)  # fmt: skip
            assert said.status_code == 202, said.text
            posted = read_until(watcher.stdout, "intervention.posted")[-1]
            assert "\x1b" not in posted and posted.endswith("Look �[31mhere")
            stop = httpx.post(f"{url}/ad/v1/w/{team}/debates/{debate}/stop", json={},
                              headers=auth(a.token), timeout=30)  # fmt: skip
            assert stop.status_code == 200, stop.text
            assert watcher.wait(timeout=60) == 0, watcher.stderr.read()
            rest = watcher.stdout.read().splitlines()
            assert rest[-1].startswith("#") and " debate.completed " in rest[-1] + " "
        finally:
            watcher.kill()

        seq = int(posted.split()[0][1:])
        again = cli(url, a.token, "--json", "--workspace", team, "debates", "watch", debate,
                    "--from", str(seq))  # fmt: skip
        out, err = again.communicate(timeout=60)
        assert again.returncode == 0, err
        events = [json.loads(line) for line in out.splitlines()]
        assert [e["seq"] for e in events] == list(range(seq + 1, seq + 1 + len(events)))
        assert events and events[-1]["type"] == "debate.completed"

        ended = cli(url, a.token, "--workspace", team, "debates", "watch", debate,
                    "--from", str(events[-1]["seq"]))  # fmt: skip
        out, err = ended.communicate(timeout=60)  # an ended debate: nothing newer, exit at once
        assert (ended.returncode, out) == (0, ""), err


def test_watch_speaks_both_languages():
    for lang in ("en", "zh"):
        done = subprocess.run([sys.executable, "-m", "agents_debate", "--lang", lang, "debates",
                               "watch", "--help"], capture_output=True, text=True, timeout=60)  # fmt: skip
        assert done.returncode == 0
        assert tr("cli.cmd.watch", lang) in done.stdout.replace("\n", " ").replace("  ", " ")
        assert "--from SEQ" in done.stdout
