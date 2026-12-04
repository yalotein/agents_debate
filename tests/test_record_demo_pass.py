"""The ffmpeg pass of the demo recordings (``scripts/record_demo_cut.py``) on small recordings: a
cut with a wait left out, the encode, and the checks that read the result back. These tests need
ffmpeg; where it is absent they are skipped.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.record_demo_cut import (
    CARET,
    FPS,
    Shot,
    black_runs,
    check,
    cuts,
    encode,
    faststart,
    motion,
    origin,
    probe,
    stills,
)

#: Three captions, one a shot: what the walk's captions are to ``cuts``.
CAPTIONS = {"a": "First.", "b": "Second.", "c": "Third."}


def recording(path: Path, colours: list[tuple[str, float]]) -> None:
    """A raw WebM of full frames in the given colours, each for its seconds."""
    inputs, letters = [], []
    for n, (colour, seconds) in enumerate(colours):
        inputs += ["-f", "lavfi", "-i", f"color=c={colour}:s=1440x844:r=25:d={seconds}"]
        letters.append(f"[{n}:v]")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            *inputs,
            "-filter_complex",
            "".join(letters) + f"concat=n={len(colours)}:v=1:a=0,format=yuv420p[v]",
            "-map",
            "[v]",
            "-c:v",
            "libvpx",
            "-deadline",
            "realtime",
            "-cpu-used",
            "8",
            str(path),
        ],
        check=True,
        timeout=120,
    )  # fmt: skip


def blue_bands(path: Path) -> None:
    """A stand-in for the caption sheet: two blue bands."""
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=1440x112:r=25",
            "-frames:v",
            "1",
            str(path),
        ],
        check=True,
        timeout=60,
    )  # fmt: skip


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="SKIPPED: ffmpeg")


@needs_ffmpeg
def test_a_small_recording_is_cut_encoded_and_read_back(tmp_path):
    raw, captions, out = (tmp_path / name for name in ("raw.webm", "sheet.png", "out.mp4"))
    # White, the first clap's black, a red page for 4.4 s, the last clap's black.
    recording(raw, [("white", 1.0), ("black", 0.6), ("red", 4.4), ("black", 0.6)])
    blue_bands(captions)
    runs = black_runs(raw)
    assert runs == [(1.0, 1.6), (6.0, 6.56)]  # the last black frame, at the end of the file
    # The claps were made at 1000.0 and 1005.0 on the wall clock.
    zero = origin(1000.0, 1005.0, runs)
    assert zero == pytest.approx(999.0)
    shots = [Shot("a", zero + 1.6, zero + 4.0, 4.0), Shot("b", zero + 4.0, zero + 6.0, 1.0)]
    segments = cuts(shots, zero, CAPTIONS, "en")
    assert [segment.speed for segment in segments] == [1.0, 2.0]  # two seconds shown in one
    encode(raw, captions, out, segments)
    facts = check(out, segments)
    assert (facts["codec_name"], facts["width"], facts["height"], facts["pix_fmt"]) == (
        "h264",
        1440,
        900,
        "yuv420p",
    )
    assert facts["streams"] == 1 and faststart(out)
    assert facts["duration"] == pytest.approx(2.4 + 1.0, abs=0.2)
    assert motion(out)[:3] == [0, 0, 0]  # the red page never moved, cut or no cut
    assert stills(out) == [pytest.approx(facts["duration"], abs=0.05)]
    assert facts["stills"] == [pytest.approx(facts["duration"], abs=0.05)]
    assert probe(out) == {key: value for key, value in facts.items() if key != "stills"}


@needs_ffmpeg
def test_a_wait_in_the_middle_of_a_shot_is_not_in_the_video(tmp_path):
    raw, captions, out = (tmp_path / name for name in ("raw.webm", "sheet.png", "out.mp4"))
    # Black, a red page, three seconds the page took to answer (green), a blue page, black.
    recording(
        raw,
        [("black", 0.4), ("red", 2.0), ("green", 3.0), ("blue", 2.0), ("black", 0.4)],
    )
    blue_bands(captions)
    shots = [Shot("a", 0.4, 7.4, 4.0, ((2.4, 5.4),))]
    [segment] = cuts(shots, 0.0, CAPTIONS, "en")
    assert segment.pieces == ((0.4, 2.0), (5.4, 2.0)) and segment.text.endswith("(a wait is cut)")
    encode(raw, captions, out, [segment])
    facts = check(out, [segment])
    assert facts["duration"] == pytest.approx(4.0, abs=0.2)
    moved = [at for at, count in enumerate(motion(out)) if count >= CARET]
    assert moved[0] == 2 * FPS and len(moved) == FPS  # one change, seen for the second after it


@needs_ffmpeg
def test_a_wait_that_ends_with_the_shot_leaves_nothing_for_trim_to_run_away_with(tmp_path):
    raw, captions, out = (tmp_path / name for name in ("raw.webm", "sheet.png", "out.mp4"))
    recording(raw, [("black", 0.4), ("red", 2.0), ("green", 3.0), ("black", 0.4)])
    blue_bands(captions)
    # The wait is the shot's last act: what follows it is a fraction of a millisecond of the shot,
    # which ffmpeg would read as no end at all and run away with the rest of the recording.
    [segment] = cuts([Shot("a", 0.4, 5.4004, 4.0, ((2.4, 5.4),))], 0.0, CAPTIONS, "en")
    assert segment.pieces == ((0.4, 2.0),) and segment.text.endswith("(a wait is cut)")
    encode(raw, captions, out, [segment])
    facts = check(out, [segment])
    assert facts["duration"] == pytest.approx(2.0, abs=0.01)


@needs_ffmpeg
def test_a_picture_that_sits_still_too_long_fails_the_check(tmp_path):
    raw, captions, still = (tmp_path / name for name in ("raw.webm", "sheet.png", "still.mp4"))
    recording(raw, [("black", 0.4), ("red", 5.0), ("black", 0.4)])
    blue_bands(captions)
    # Two shots of a page that does not change between them: one still stretch on screen.
    shots = [Shot("a", 0.4, 2.9, 4.0), Shot("b", 2.9, 5.4, 4.0)]
    segments = cuts(shots, 0.0, CAPTIONS, "en")
    encode(raw, captions, still, segments)
    with pytest.raises(AssertionError, match="sits still for 5.00 s"):
        check(still, segments)


def clip(path: Path, source: str, place: str) -> None:
    """Three seconds of a red page, 1440x900, with a small lavfi ``source`` on it where ``place``
    (the overlay's x, y and enable) puts it."""
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=red:s=1440x900:r=25:d=3",
            "-f",
            "lavfi",
            "-i",
            source,
            "-filter_complex",
            f"[0:v][1:v]overlay={place},format=yuv420p[v]",
            "-map",
            "[v]",
            "-c:v",
            "libx264",
            "-crf",
            "20",
            str(path),
        ],
        check=True,
        timeout=120,
    )  # fmt: skip


@needs_ffmpeg
def test_nothing_moved_means_nothing_larger_than_a_caret_moved(tmp_path):
    caret, box, top = (tmp_path / name for name in ("caret.mp4", "box.mp4", "top.mp4"))
    clip(caret, "color=c=white:s=2x16:r=25:d=3", "x=100:y=400:enable='lt(mod(t,1),0.5)'")
    clip(box, "color=c=blue:s=60x40:r=25:d=3", "x='100+200*t':y=400")
    clip(top, "color=c=blue:s=60x40:r=25:d=3", "x='100+200*t':y=100")
    assert 1 <= max(motion(caret)) < CARET  # the caret blinks twice a second: nothing moved
    assert stills(caret) == [pytest.approx(3.0, abs=0.1)]
    assert max(motion(box)) >= CARET and max(stills(box)) < 0.2  # it slides the whole time
    # The whole page is watched: a topic typed into the header's box is a change too.
    assert max(motion(top)) >= CARET and max(stills(top)) < 0.2
