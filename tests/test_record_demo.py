"""The demo recordings' script, walk and cut (``scripts/record_demo*.py``), without a browser, a
stack or ffmpeg.

The script: the six speeches of each language, played through the hub's ledger the way
``test_scripted_cli.py`` plays the join script. A speech that skipped a duty, or a footer item the
hub drops, would leave the video showing a ledger other than the one its captions describe. The
walk: every step has its caption, and every wait for the page its rest. The cut: the arithmetic
that places the shots on the recording, leaves their waits out and speeds up the long ones, the
caption sheet, the ffmpeg graph, and what the tools' logs and the file's head say. The pass
itself, on small recordings, is ``test_record_demo_pass.py``.
"""

import ast
import json
import re
import struct
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents_debate.engine.judge import parse_judge_output
from agents_debate.protocol.footer import PARSED, parse_speech
from agents_debate.protocol.ledger import apply_footer, blind, close, obligations, view
from agents_debate.protocol.stages import misses
from scripts.record_demo_cut import (
    CARET,
    FPS,
    SLACK,
    Shot,
    cuts,
    faststart,
    graph,
    origin,
    parse_black,
    parse_probe,
    parse_stills,
    pieces,
    sheet_html,
    speed_for,
)
from scripts.record_demo_take import AT, GAP, POINTER, REST, Hand, Take, taken, typing
from scripts.record_demo_text import CAPTION_MAX, WORDS

ROOT = Path(__file__).resolve().parents[1]

#: The six speeches in the order the room shows them (the first speaker moves one seat a round).
ORDER = [
    ("A", 1, "opening"),
    ("B", 1, "opening"),
    ("B", 2, "rebuttal"),
    ("A", 2, "rebuttal"),
    ("A", 3, "closing"),
    ("B", 3, "closing"),
]
CAPTIONS = {"a": "First.", "b": "Second.", "c": "Third."}
#: The pages the demo's three sources are at, under the loopback address.
SOURCES = ("ci-split", "flaky-tests", "split-runs")


def speech_of(words, key: str) -> str:
    return words.speeches[key] if key in words.speeches else words.turns[key].speech


def addresses(words) -> list[str]:
    """The source addresses of every speech, the agent's and the person's."""
    return [
        source["url"]
        for key in [*words.speeches, *words.turns]
        for source in parse_speech(speech_of(words, key)).footer.get("sources", [])
    ]


#: What each speech is told to answer: the person's first two turns carry no duty, Robin is told
#: to answer the claim Dana rebutted, and Dana's last turn carries the question and the attack.
OFFERED = {
    "A:opening": set(),
    "B:opening": set(),
    "B:rebuttal": set(),
    "A:rebuttal": {("A1", "B")},
    "A:closing": set(),
    "B:closing": {("Q1", "A"), ("B1", "A")},
}


# The script.


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_the_demo_script_gives_the_ledger_the_captions_describe(lang):
    words = WORDS[lang]
    log: list = []
    claims: set = set()
    for seat, round_, stage in ORDER:
        key = f"{seat}:{stage}"
        speech = parse_speech(speech_of(words, key))
        assert speech.parse == PARSED, (key, speech.code)
        shown = blind(log, seat) if stage == "opening" else log  # an opener sees no other opener
        told = obligations(shown, seat)
        assert not misses(stage, speech.footer, told), f"{key} skips a duty"
        # What the turn form offers the person, as the video shows it.
        assert {(duty["label"], duty["by"]) for duty in told} == OFFERED[key]
        new, dropped = apply_footer(log, seat, round_, stage, speech.footer, told, {"A", "B"})
        assert dropped == 0, f"{key}: a footer item was dropped"
        log.extend(new)
        claims |= {entry["label"] for entry in new if entry["type"] == "claim.added"}
    log.extend(close(log))

    ledger = view(log)
    assert claims == {"A1", "A2", "B1"}
    assert {label: claim["status"] for label, claim in ledger["claims"].items()} == {
        "A1": "conceded",
        "A2": "open",
        "B1": "contested",
    }
    assert {label: q["status"] for label, q in ledger["questions"].items()} == {
        "Q1": "answered",
        "Q2": "unanswered",
    }
    assert [spot["source"] for spot in ledger["blind_spots"]] == [
        "unexamined_claim",
        "unanswered_question",
    ]
    # No hostname is in a frame: every source the ledger lists is at a loopback address.
    assert addresses(words) == [f"http://127.0.0.1/{page}" for page in SOURCES]
    prose, verdict = parse_judge_output(words.verdict)
    assert len(prose.splitlines()) == 6  # the six numbered sections; the JSON block is apart
    assert verdict["confidence"] == 0.6 and verdict["recommendation"].lower() in prose.lower()
    assert verdict["decisive_claims"] == ["A1", "B1"] and set(verdict["decisive_claims"]) <= claims
    assert list(verdict) == ["recommendation", "confidence", "decisive_claims", "blind_spots"]


def test_both_languages_play_the_same_demo():
    en, zh = WORDS["en"], WORDS["zh"]
    assert en.speeches.keys() == zh.speeches.keys() and en.turns.keys() == zh.turns.keys()
    assert en.captions.keys() == zh.captions.keys() and len(en.captions) >= 20
    for key, turn in en.turns.items():  # the same moves, whatever the language
        other = zh.turns[key]
        assert (
            turn.claim is None,
            turn.reply and turn.reply[:2],
            turn.answer and turn.answer[0],
        ) == (
            other.claim is None,
            other.reply and other.reply[:2],
            other.answer and other.answer[0],
        )
        assert (turn.move and turn.move[:2], turn.would_change is None) == (
            other.move and other.move[:2],
            other.would_change is None,
        )
    for lang, words in WORDS.items():
        over = {
            key: len(text) for key, text in words.captions.items() if len(text) > CAPTION_MAX[lang]
        }
        assert not over, over  # every caption fits its band in the interface language
        assert f"{words.account}@example.test".isascii()  # typed into the sign-in form


def test_every_caption_belongs_to_one_shot_of_the_walk_and_every_shot_has_one():
    walk = (ROOT / "scripts" / "record_demo_walk.py").read_text()
    shots = re.findall(r'take\.shot\("([a-z]+)"', walk)
    assert shots and len(shots) == len(set(shots)), "the walk marks a shot twice"
    assert set(shots) == set(WORDS["en"].captions), set(shots) ^ set(WORDS["en"].captions)


class Waits(ast.NodeVisitor):
    """Every wait for the page in a Python file: (in a ``take.rest()``, line number), in order."""

    def __init__(self) -> None:
        self.found, self.rest, self.shot = [], 0, False

    def visit_FunctionDef(self, node) -> None:
        outer, self.shot = self.shot, False  # what leads up to a function's first shot is not cut
        self.generic_visit(node)
        self.shot = outer

    def visit_With(self, node) -> None:
        resting = ast.unparse(node.items[0].context_expr) == "take.rest()"
        self.rest += resting
        for statement in node.body:
            self.visit(statement)
        self.rest -= resting

    def visit_Call(self, node) -> None:
        name = ast.unparse(node.func)
        if name == "take.shot":
            self.shot = True
        if name.split(".")[-1] == "wait_for" or name.split(".")[-1].startswith("to_"):
            self.found.append((self.rest > 0 or not self.shot, node.lineno))
        self.generic_visit(node)


def test_every_wait_of_the_walk_is_cut_out_of_its_video():
    """A wait outside a rest would be sped up with its shot: a page loading at eight times its
    speed, under a caption that says so, instead of the click and then the page."""
    waits = Waits()
    waits.visit(ast.parse((ROOT / "scripts" / "record_demo_walk.py").read_text()))
    assert len(waits.found) >= 40  # the walk waits for the page at every step
    bare = [line for rested, line in waits.found if not rested]
    assert not bare, f"waits outside a take.rest() at lines {bare}"


# The cut.


def test_a_shot_longer_than_its_target_is_sped_up_in_half_steps():
    assert [speed_for(raw, 4.0) for raw in (0.5, 3.9, 4.0, 4.5)] == [1.0] * 4
    # Up to half a second over, the shot keeps its own pace: a shot does not jump to one and a
    # half over a few hundredths of a second.
    assert [speed_for(raw, 4.0) for raw in (4.6, 5.9, 6.0, 6.1, 9.1, 13.1)] == [
        1.5,
        1.5,
        1.5,
        2.0,
        2.5,
        3.5,
    ]


def test_a_wait_shorter_than_a_gap_stays_and_longer_ones_come_out_whole():
    assert taken([(0.0, 0.49), (0.0, 0.5), (1.0, 9.0)]) == 8.5  # only from GAP on
    assert pieces(10.0, 8.0, [(12.0, 12.3)]) == [(10.0, 8.0)]  # too short to be worth a cut
    assert pieces(10.0, 8.0, [(12.0, 13.0), (15.0, 16.5)]) == [
        (10.0, 2.0),
        (13.0, 2.0),
        (16.5, 1.5),
    ]
    # Clipped to the shot; a wait that reaches past its predecessor is one cut, not two.
    assert pieces(10.0, 8.0, [(9.0, 10.5), (14.0, 16.0), (15.0, 15.8), (17.5, 19.0)]) == [
        (10.5, 3.5),
        (16.0, 1.5),
    ]
    assert pieces(10.0, 8.0, [(10.0, 18.0)]) == []
    # What a wait leaves at the end of a shot is no piece unless a frame fits in it.
    assert pieces(10.0, 8.0, [(12.0, 18.0)]) == [(10.0, 2.0)]
    assert pieces(10.0, 8.0, [(12.0, 17.99)]) == [(10.0, 2.0)]
    frame = pieces(10.0, 8.0, [(12.0, 17.96)])
    assert [at for at, _ in frame] == [10.0, 17.96] and frame[1][1] == pytest.approx(0.04)


def test_cuts_place_the_shots_on_the_recording_and_say_what_was_changed():
    shots = [
        Shot("a", 100.0, 103.0, 4.0),
        Shot("b", 103.0, 111.0, 4.0),  # eight seconds of typing: twice as fast
        Shot("c", 111.0, 120.0, 4.0, ((113.0, 116.0),)),  # three seconds of waiting in the middle
    ]
    segments = cuts(shots, 99.0, CAPTIONS, "en")
    assert [(segment.pieces, segment.speed) for segment in segments] == [
        (((1.0, 3.0),), 1.0),
        (((4.0, 8.0),), 2.0),
        (((12.0, 2.0), (17.0, 4.0)), 1.5),
    ]
    assert [segment.text for segment in segments] == [
        "First.",
        "Second. (sped up 2×)",
        "Third. (sped up 1.5×) (a wait is cut)",
    ]
    assert [segment.shown for segment in segments] == [3.0, 4.0, 4.0]
    assert all(
        s.shown <= shot.fit + SLACK for s, shot in zip(segments, shots)
    )  # never past the slack
    both = cuts(shots, 99.0, {"a": "甲。", "b": "乙。", "c": "丙。"}, "zh")
    assert [segment.text for segment in both] == [
        "甲。",
        "乙。（2 倍速）",
        "丙。（1.5 倍速）（剪去一段等待）",
    ]
    whole = cuts([Shot("c", 100.0, 104.0, 4.0, ((101.0, 103.0),))], 99.0, CAPTIONS, "en")
    assert whole[0].pieces == ((1.0, 1.0), (4.0, 1.0)) and whole[0].text == "Third. (a wait is cut)"
    last = cuts([Shot("c", 100.0, 104.0, 4.0, ((101.0, 104.0),))], 99.0, CAPTIONS, "en")
    assert last[0].pieces == ((1.0, 1.0),) and last[0].text == "Third. (a wait is cut)"


class Page:
    """A page that answers what the take asks of it, and remembers what it was asked."""

    def __init__(self) -> None:
        self.waits: list[float] = []  # the pauses, in ms
        self.placed: list[tuple[float, float]] = []  # where the arrow was put
        self.clicked: list[tuple[float, float]] = []  # where the mouse went down and up
        self.typed: list[str] = []  # what was put in the field, a call at a time
        self.mouse = SimpleNamespace(click=lambda x, y: self.clicked.append((x, y)))
        self.keyboard = SimpleNamespace(insert_text=self.typed.append)

    def wait_for_timeout(self, ms: float) -> None:
        self.waits.append(ms)

    def evaluate(self, script: str, at: list[float]) -> None:
        self.placed.append((at[0], at[1]))


class Field:
    """An input on the page: 200 by 40 px at (100, ``top``), 300 unless the page is scrolled."""

    cleared: list[str] = []

    def __init__(self, top: float = 300.0) -> None:
        self.top = top
        self.scrolled: list[str] = []  # the scripts it was asked to run, to scroll the page

    def scroll_into_view_if_needed(self) -> None:
        pass

    def bounding_box(self) -> dict[str, float]:
        return {"x": 100.0, "y": self.top, "width": 200.0, "height": 40.0}

    def evaluate(self, script: str) -> None:
        self.scrolled.append(script)
        self.top = 400.0  # in the middle of the page

    def fill(self, value: str) -> None:
        self.cleared.append(value)


def test_a_rest_is_left_out_of_the_shot_and_the_shot_still_gets_its_time():
    page = Page()
    take = Take(CAPTIONS, page)
    with take.shot("a", 2.0):
        began = time.time()
        time.sleep(0.1)  # what the hand did
        did = time.time() - began
        with take.rest():
            time.sleep(0.6)  # a wait the video does without
    [shot] = take.shots
    assert GAP <= shot.rests[0][1] - shot.rests[0][0] < 1.0
    # The shot rests on its last picture for the target less the hand's work: the wait does not
    # count as time on screen, as it would if the rest were only sped up with the rest.
    assert page.waits == [pytest.approx((2.0 - REST - did) * 1000, abs=150)]
    page = Page()
    take = Take(CAPTIONS, page)
    with take.shot("b", 1.5):  # nothing but a wait: the shot still lasts its time on screen
        with take.rest():
            time.sleep(1.6)
    assert page.waits == [pytest.approx((1.5 - REST) * 1000, abs=150)]
    # A shot may be given more time than a still picture may have: how long the picture sits still
    # is what the video is checked for, not what a shot was aimed at.
    page = Page()
    take = Take(CAPTIONS, page)
    with take.shot("c", 5.0):
        time.sleep(0.05)
    assert take.shots[0].fit == 5.0 and page.waits == [pytest.approx(4550, abs=150)]


def test_the_hand_glides_the_page_s_arrow_to_what_it_clicks_and_the_mouse_lands_under_its_tip():
    page = Page()
    hand = Hand(page)
    hand.click(Field(), 0.2)
    assert (
        len(page.placed) == 12 and page.placed[0] != page.placed[-1]
    )  # a glide, 60 steps a second
    assert page.placed[-1] == pytest.approx((200.0, 320.0))  # the middle of the field
    assert page.clicked == [(200.0, 320.0)] and hand.at == (200.0, 320.0)
    assert sum(page.waits) == pytest.approx(200)
    # The arrow is the page's, and it is the same one the script that puts it there draws.
    assert "demo-hand" in AT and POINTER.count("demo-hand") == 2
    assert "pointer-events:none" in POINTER and "z-index:2147483647" in POINTER


def test_what_sits_under_the_page_s_sticky_top_is_brought_into_the_middle_before_the_click():
    """The app's bar, and in a room the turn strip, stay over the top of the page: an element
    there is in view, so nothing scrolls to it, and the click lands on what covers it."""
    page = Page()
    field = Field(top=24.0)
    Hand(page).click(field, 0.2)
    assert field.scrolled == ["el => el.scrollIntoView({block: 'center'})"]
    assert page.placed[-1] == pytest.approx((200.0, 420.0))  # where it is once in the middle
    assert page.clicked == [(200.0, 420.0)]
    page, field = Page(), Field()
    Hand(page).click(field, 0.2)
    assert field.scrolled == [] and page.clicked == [(200.0, 320.0)]  # in reach already


def test_typing_puts_in_a_frame_s_worth_of_characters_a_call():
    page = Page()
    typing(page, Hand(page), Field(), "abcdefghi", 14)
    assert page.typed == ["abc", "def", "ghi"]  # 40 ms a frame at 14 ms a character: three
    assert page.waits[-3:] == [42, 42, 42] and Field.cleared == [""]
    typing(page, Hand(page), Field(), "abc", 55)
    assert page.typed[-3:] == ["a", "b", "c"]  # slower than a frame a character: one a call
    typing(page, Hand(page), Field(), "abcdefghi", 6)
    assert page.typed[-2:] == ["abcdefg", "hi"]  # seven a frame and the rest


def test_the_recorder_draws_its_own_pointer_and_never_the_action_overlay():
    """Playwright's action overlay makes every input event wait half a second for the screencast,
    and prints what is typed, passwords included."""
    recorder = (ROOT / "scripts" / "record_demo.py").read_text()
    assert "context.add_init_script(POINTER)" in recorder
    assert "show_actions" not in recorder


def test_a_cut_that_cannot_be_read_fails_before_a_video_is_made():
    with pytest.raises(ValueError, match="on screen for 0.40 s"):
        cuts([Shot("a", 100.0, 100.4, 4.0)], 100.0, CAPTIONS, "en")
    with pytest.raises(ValueError, match="starts before the one before it ends"):
        cuts([Shot("a", 100.0, 104.0, 4.0), Shot("b", 103.0, 106.0, 4.0)], 100.0, CAPTIONS, "en")


def test_the_graph_trims_each_shot_and_writes_its_caption_under_it():
    shots = [Shot("a", 100.0, 103.0, 4.0), Shot("b", 103.0, 111.0, 4.0, ((105.0, 107.0),))]
    assert graph(cuts(shots, 99.0, CAPTIONS, "en")).split(";") == [
        "[0:v]split=3[s0][s1][s2]",
        "[1:v]split=3[c0][c1][c2]",
        "[s0]trim=start=1.000:duration=3.000,setpts=(PTS-STARTPTS)/1.0,fps=25,"
        "pad=1440:900:0:0:color=0x1A1A1A[p0]",
        "[c0]crop=1440:56:0:0,format=rgba[o0]",
        "[p0][o0]overlay=0:844[v0]",
        "[s1]trim=start=4.000:duration=2.000,setpts=(PTS-STARTPTS)/1.5,fps=25,"
        "pad=1440:900:0:0:color=0x1A1A1A[p1]",
        "[c1]crop=1440:56:0:56,format=rgba[o1]",
        "[p1][o1]overlay=0:844[v1]",
        "[s2]trim=start=8.000:duration=4.000,setpts=(PTS-STARTPTS)/1.5,fps=25,"
        "pad=1440:900:0:0:color=0x1A1A1A[p2]",
        "[c2]crop=1440:56:0:56,format=rgba[o2]",
        "[p2][o2]overlay=0:844[v2]",
        "[v0][v1][v2]concat=n=3:v=1:a=0,format=yuv420p[out]",
    ]


def test_the_caption_sheet_is_one_band_per_shot_with_the_note_dimmer():
    page = sheet_html([("Sign in.", ""), ("Step 2.", " (sped up 2×)")], "zh")
    assert page.count('class="row"') == 2 and 'lang="zh"' in page and "height:56px" in page
    assert "<span>Sign in.</span>" in page
    # The note's space is a no-break one: a flex box drops an ordinary space at an item's start.
    assert '<span class="note">&nbsp;(sped up 2×)</span>' in page
    assert sheet_html([("<b>&", "")], "en").count("&lt;b&gt;&amp;") == 1  # a caption is text


def test_the_clock_of_the_recording_comes_from_the_two_claps():
    runs = [(0.04, 0.44), (60.0, 60.4)]
    assert origin(1000.0, 1060.0, runs) == pytest.approx(999.98)  # each clap gives it once
    with pytest.raises(ValueError, match="120 ms apart"):
        origin(1000.0, 1060.08, runs)
    with pytest.raises(ValueError, match="1 black stretch"):
        origin(1000.0, 1060.0, runs[:1])


def test_what_blackdetect_logs_say():
    log = (
        "[blackdetect @ 0x0] black_start:0.04 black_end:0.44 black_duration:0.4\n"
        "[blackdetect @ 0x0] black_start:60 black_end:60.4 black_duration:0.4\n"
    )
    assert parse_black(log) == [(0.04, 0.44), (60.0, 60.4)]
    assert parse_black("black_duration: 0.4") == []  # a stretch that never ended is not reported
    report = json.dumps(
        {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": 1440,
                    "height": 900,
                    "pix_fmt": "yuv420p",
                },
                {"codec_type": "audio", "codec_name": "aac"},
            ],
            "format": {"duration": "12.5", "size": "123456"},
        }
    )  # fmt: skip
    assert parse_probe(report) == {
        "streams": 2,
        "codec_name": "h264",
        "width": 1440,
        "height": 900,
        "pix_fmt": "yuv420p",
        "duration": 12.5,
        "size": 123456,
    }


def test_a_still_is_a_run_of_frames_in_which_nothing_larger_than_a_caret_moved():
    still = [0] * 150
    assert parse_stills(still) == [150 / FPS]  # six seconds from the first frame
    moved = [CARET] * 4 + [0] * 74 + [CARET] * 3 + [CARET - 1] * 50
    # The first four frames move (nothing to hold); then 74 still frames from frame 4 on cover
    # the second before too; then a change; then only a caret blinks.
    assert parse_stills(moved) == [(74 + FPS - 1) / FPS, (50 + FPS - 1) / FPS]
    assert parse_stills([CARET] * 100) == []


def boxes(*kinds: bytes) -> bytes:
    return b"".join(struct.pack(">I4s", 8, kind) for kind in kinds)


def test_the_index_must_come_before_the_pictures(tmp_path):
    front, back = tmp_path / "front.mp4", tmp_path / "back.mp4"
    front.write_bytes(boxes(b"ftyp", b"moov", b"mdat"))
    back.write_bytes(boxes(b"ftyp", b"free", b"mdat", b"moov"))
    assert faststart(front) and not faststart(back)
