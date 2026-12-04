"""Records one demo video of the web app; ``record_demo.sh`` starts the stack and runs this.

    bash scripts/record_demo.sh en docs/assets/demo-video/demo.en.mp4

One browser plays the walk of ``record_demo_walk.py`` in the interface language ``en`` or ``zh``:
sign in, open the team, set up a debate with a local agent and a human seat, follow it live and
answer from the turn form, read the result, publish it to memory, start a follow-up from the
report's dialog, stop it and read the Lineage tab of its report.
The agent's speeches are the scripted debater's (``tests/runner/scripted.py``) with the words of
``record_demo_text.py``: no model writes anything. The person's turns are typed into the form.
``Take`` marks a shot at each step and ``record_demo_cut`` cuts them into the video. Only the
accounts this script makes appear, and the browser's own chrome is not recorded.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import expect, sync_playwright  # noqa: E402

from agents_debate.faces.webapp import DIST  # noqa: E402
from agents_debate.identity import Platform  # noqa: E402
from agents_debate.web_session import forward  # noqa: E402
from scripts.record_demo_cut import (  # noqa: E402
    BAND,
    black_runs,
    check,
    cuts,
    encode,
    origin,
    sheet_html,
)
from scripts.record_demo_take import PAGE_HEIGHT, POINTER, WIDTH, Hand, Take  # noqa: E402
from scripts.record_demo_text import WORDS  # noqa: E402
from scripts.record_demo_walk import arrive, live, result, seats  # noqa: E402
from tests.runner.scripted import scripted_cli  # noqa: E402
from tests.service.support import PASSWORD, Person, am_root  # noqa: E402
from tests.tier2 import QA_DSN, throwaway  # noqa: E402
from tests.web.catalogue import catalogue  # noqa: E402
from tests.web.test_two_browsers_live import serve_with_runner  # noqa: E402

LOCALES = {"en": "en-US", "zh": "zh-CN"}
CLAP = "<!doctype html><html><body style='margin:0;background:#000'></body></html>"


def locale(lang: str) -> dict[str, str]:
    """The interface's own words, to address its buttons by what they say: the language's files
    as the app merges them (``web/src/i18n.ts``)."""
    return catalogue(lang)


def account(email: str) -> Person:
    """The demo's account, made as ``tests.service.support.person()`` makes one, under a fixed
    address: the room calls a person by the part of it before the @."""
    assert throwaway(QA_DSN)
    root = am_root()
    made = subprocess.run(
        [
            str(root / ".venv/bin/python"),
            "-m",
            "agents_memory.memory.cli",
            "--json",
            "admin",
            "users",
            "create",
            "--email",
            email,
            "--password-stdin",
        ],
        cwd=root,
        input=PASSWORD + "\n",
        capture_output=True,
        text=True,
        timeout=120,
        env={"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "AGENTS_MEMORY_DSN": QA_DSN},
    )
    assert made.returncode == 0, made.stderr[-500:]
    _, session = forward(Platform(), "auth.login", body={"email": email, "password": PASSWORD})
    return Person(json.loads(made.stdout)["user_id"], email, session["access_token"])


def caption_sheet(browser, segments, lang: str, out: Path) -> None:
    """The captions of all shots, one band each, as one image."""
    rows = sheet_html([(segment.caption, segment.note) for segment in segments], lang)
    band = {"width": WIDTH, "height": BAND * len(segments)}
    page = browser.new_context(viewport=band, device_scale_factor=1).new_page()
    page.set_content(rows)
    page.screenshot(path=str(out), clip={"x": 0, "y": 0, **band})
    page.close()


def record(lang: str, target: Path) -> dict:
    """Records, cuts and checks ``lang``'s video into ``target``.

    Returns what the file is and the shots as cut.
    """
    words, t = WORDS[lang], locale(lang)
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` first"
    os.environ["AGENTS_DEBATE_CITATION_CHECK"] = "0"  # no source is probed: the demo stays offline
    work = Path(tempfile.mkdtemp(prefix="ad-demo-"))
    owner = account(f"{words.account}@example.test")
    _, made = forward(
        Platform(), "workspaces.create", bearer=owner.token, body={"name": words.team}
    )
    team = made["team_id"]
    gate = work / "go"  # the agent's first speech starts when this file exists
    cli = scripted_cli(work, words.speeches, words.verdict, gate=gate, gate_wait=600.0)
    server, base = serve_with_runner(cli, work / "serve.log")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(
                viewport={"width": WIDTH, "height": PAGE_HEIGHT},
                record_video_dir=str(work),
                record_video_size={"width": WIDTH, "height": PAGE_HEIGHT},
                locale=LOCALES[lang],
                color_scheme="light",
            )
            context.add_init_script(POINTER)
            page = context.new_page()
            page.set_default_timeout(30000)
            expect.set_options(timeout=30000)  # a loaded machine answers slowly
            take, hand = Take(words.captions, page), Hand(page)
            marks = {"first": None, "last": None, "shots": []}  # to cut again without a recording
            page.wait_for_timeout(700)
            marks["first"] = first = time.time()
            page.set_content(CLAP)  # black: where the video's clock starts
            page.wait_for_timeout(400)
            try:
                debate = arrive(page, hand, take, words, t, lang, base, team)
                seats(page, hand, take, words, t)
                live(page, hand, take, words, t, lang, gate)
                result(page, hand, take, words, t, base, team, debate, gate)
                page.wait_for_timeout(300)
                marks["last"] = last = time.time()
                page.goto("about:blank")
                page.set_content(CLAP)  # black again: the clock, a second time
                page.wait_for_timeout(500)
            finally:  # what a failed walk leaves is kept with its recording, complete
                marks["shots"] = [asdict(shot) for shot in take.shots]
                (work / "take.json").write_text(json.dumps(marks))
                context.close()
            raw = Path(page.video.path())
            zero = origin(first, last, black_runs(raw))
            segments = cuts(take.shots, zero, words.captions, lang)
            for segment in segments:  # the cut, for whoever reads the captions against it
                print(
                    f"{segment.key:11} {segment.raw:5.1f} s shown in {segment.shown:4.1f} s"
                    f"{segment.note}",
                    flush=True,
                )
            caption_sheet(browser, segments, lang, work / "captions.png")
        encode(raw, work / "captions.png", work / target.name, segments)
        facts = check(work / target.name, segments)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work / target.name, target)
        shutil.rmtree(work, ignore_errors=True)
        return facts, segments
    except BaseException:
        print(f"the raw recording and the logs are kept in {work}", file=sys.stderr)
        raise
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("lang", choices=sorted(WORDS))
    parser.add_argument("out", type=Path, help="the MP4 to write")
    args = parser.parse_args(argv)
    facts, _ = record(args.lang, args.out)
    holds = ", ".join(f"{length:.1f}" for length in facts["stills"] if length >= 2) or "none"
    print(
        f"{args.out}: {facts['duration']:.1f} s, {facts['size'] / 1e6:.1f} MB; still stretches"
        f" of 2 s or more: {holds}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
