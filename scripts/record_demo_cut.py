"""The cut of a demo recording: captions, the ffmpeg pass and the checks.

``record_demo.py`` records the page at 1440x844 while ``record_demo_take`` marks its shots: a
stretch of the recording with one caption, and the waits for the page in it. ``cuts`` places the
shots on the raw video's time line with their waits left out, each sped up in steps of one half
where what is left ran longer than its target and the ``SLACK``. ``sheet_html`` lays the captions
on one image, a band per shot; ``graph`` is the ffmpeg pass that trims every shot, pads the page
to 1440x900 and writes its band under it. ``probe``, ``faststart`` and ``stills`` read the result
back. Nothing here opens a browser, so the tests cover all of it directly.
"""

from __future__ import annotations

import html
import json
import math
import re
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path

from scripts.record_demo_take import GAP, PAGE_HEIGHT, STILL, WIDTH, Shot, Span, taken

FPS = 25
HEIGHT = 900  # the video: the page over the band that holds the caption
BAND = HEIGHT - PAGE_HEIGHT
SHORT = 1.0  # seconds a shot is on screen, at least
SLACK = 0.5  # seconds a shot may run past its target at its own pace; beyond, it is sped up
LONG = 180.0  # seconds a video may run, at most
BIG = 20_000_000  # bytes a video may take, at most
BLOCK = 8  # the picture is read in blocks of so many pixels
STEP = 24  # a block moved when its mean grey level changed by this much
CARET = 4  # fewer moving blocks than this is a text caret, not a change
FONT = (
    '"Inter", "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC",'
    " sans-serif"
)
SPEED_NOTE = {"en": " (sped up {n}×)", "zh": "（{n} 倍速）"}
CUT_NOTE = {"en": " (a wait is cut)", "zh": "（剪去一段等待）"}


@dataclass(frozen=True)
class Cut:
    """One shot placed on the raw video's time line, its waits left out."""

    key: str
    caption: str
    note: str
    pieces: tuple[Span, ...]  # what is kept, as (seconds into the raw video, length) pairs
    speed: float

    @property
    def raw(self) -> float:
        """Its length on the raw video, waits out."""
        return sum(length for _, length in self.pieces)

    @property
    def shown(self) -> float:
        """Its length on screen, in seconds."""
        return self.raw / self.speed

    @property
    def text(self) -> str:
        """What the band says."""
        return self.caption + self.note


def speed_for(raw: float, fit: float) -> float:
    """The slowest speed, in steps of one half, that shows ``raw`` seconds within ``fit``; up to
    ``SLACK`` over the target the shot keeps its own pace, so that a shot does not jump from
    whole speed to one and a half over a few hundredths of a second."""
    if raw <= fit + SLACK:
        return 1.0
    return max(1.5, math.ceil(raw / fit * 2 - 1e-9) / 2)


def kept(at: float, until: float) -> list[Span]:
    """The stretch from ``at`` to ``until`` as the one piece it is, unless it is shorter than a
    frame: there is nothing in it to show, and a length of zero is one ffmpeg's ``trim`` reads as
    no end at all."""
    return [(at, until - at)] if until - at >= 1 / FPS - 1e-9 else []


def pieces(start: float, length: float, rests: list[Span]) -> list[Span]:
    """The stretch of the recording that starts at ``start`` and lasts ``length`` seconds, without
    the waits in it that lasted ``GAP`` or more: what is kept, as (start, length) pairs in order."""
    out: list[Span] = []
    at, end = start, start + length
    for began, ended in sorted(rests):
        if ended - began < GAP:
            continue
        began, ended = max(start, began), min(end, ended)
        out.extend(kept(at, began))
        at = max(at, ended)
    out.extend(kept(at, end))
    return out


def cuts(shots: list[Shot], origin: float, captions: dict[str, str], lang: str) -> list[Cut]:
    """The shots on the raw video's time line. ``origin`` is the wall clock at the video's zero.

    A shot's waits (``Take.rest``) of ``GAP`` seconds or more are left out, and its note says so.
    What is left of a shot that was sped up says so too. A shot that would be on screen for less
    than ``SHORT`` is a mistake in the walk: the viewer cannot read it, so it fails here, before a
    video is made.
    """
    out: list[Cut] = []
    end = 0.0
    for shot in shots:
        start, length = shot.start - origin, shot.end - shot.start
        if start < end - 0.05:
            raise ValueError(f"shot {shot.key} starts before the one before it ends")
        rests = [(began - origin, ended - origin) for began, ended in shot.rests]
        left = tuple(pieces(start, length, rests))
        speed, note = speed_for(sum(size for _, size in left), shot.fit), ""
        if speed > 1:
            note += SPEED_NOTE[lang].format(n=f"{speed:g}")
        if taken(rests):
            note += CUT_NOTE[lang]
        cut = Cut(shot.key, captions[shot.key], note, left, speed)
        if cut.shown < SHORT:
            raise ValueError(f"shot {shot.key} is on screen for {cut.shown:.2f} s: hold it longer")
        out.append(cut)
        end = start + length
    return out


def sheet_html(rows: list[tuple[str, str]], lang: str) -> str:
    """One page, a band per row: the caption, then its note dimmer.

    A note's leading space is written as a no-break one: the band is a flex box, which drops the
    ordinary space at the start of an item and would glue the note to the caption.
    """

    def dimmer(note: str) -> str:
        return "&nbsp;" + html.escape(note[1:]) if note.startswith(" ") else html.escape(note)

    body = "".join(
        f'<div class="row"><span>{html.escape(text)}</span>'
        f'<span class="note">{dimmer(note)}</span></div>'
        for text, note in rows
    )
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>'
        f"body{{margin:0;background:#1A1A1A;font-family:{FONT}}}"
        f".row{{box-sizing:border-box;height:{BAND}px;padding:0 24px;border-left:4px solid #C20F2C;"
        "display:flex;align-items:center;white-space:nowrap;color:#F5F5F0;font-size:20px"
        ";line-height:24px}}"
        ".note{color:#B9B9B0}</style></head><body>"
        f"{body}</body></html>"
    )


def graph(segments: list[Cut]) -> str:
    """The filter graph of the one pass: input 0 is the raw video, input 1 the caption sheet."""
    kept = [(i, at, size) for i, seg in enumerate(segments) for at, size in seg.pieces]
    n = len(kept)
    chain = [
        f"[0:v]split={n}" + "".join(f"[s{j}]" for j in range(n)),
        f"[1:v]split={n}" + "".join(f"[c{j}]" for j in range(n)),
    ]
    for j, (i, at, size) in enumerate(kept):
        chain.append(
            f"[s{j}]trim=start={at:.3f}:duration={size:.3f},"
            f"setpts=(PTS-STARTPTS)/{segments[i].speed},fps={FPS},"
            f"pad={WIDTH}:{HEIGHT}:0:0:color=0x1A1A1A[p{j}]"
        )
        chain.append(f"[c{j}]crop={WIDTH}:{BAND}:0:{i * BAND},format=rgba[o{j}]")
        chain.append(f"[p{j}][o{j}]overlay=0:{PAGE_HEIGHT}[v{j}]")
    chain.append("".join(f"[v{j}]" for j in range(n)) + f"concat=n={n}:v=1:a=0,format=yuv420p[out]")
    return ";".join(chain)


def run(*command: str) -> str:
    """A tool's output; on failure the command and the tail of what it wrote."""
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"{' '.join(command)[:300]}\n{(done.stderr or done.stdout)[-1500:]}")
    return done.stdout + done.stderr


def encode(raw: Path, sheet: Path, out: Path, segments: list[Cut]) -> None:
    """The one pass: H.264, 1440x900, yuv420p, no audio, the index at the front of the file."""
    run(
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(raw),
        "-i",
        str(sheet),
        "-filter_complex",
        graph(segments),
        "-map",
        "[out]",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(FPS),
        "-movflags",
        "+faststart",
        str(out),
    )


def parse_probe(report: str) -> dict:
    """ffprobe's JSON, reduced to the video stream and the file's duration and size."""
    body = json.loads(report)
    videos = [stream for stream in body["streams"] if stream["codec_type"] == "video"]
    return {
        "streams": len(body["streams"]),
        **{key: videos[0][key] for key in ("codec_name", "width", "height", "pix_fmt")},
        "duration": float(body["format"]["duration"]),
        "size": int(body["format"]["size"]),
    }


def probe(path: Path) -> dict:
    """What the file is: codec, size in pixels and bytes, pixel format, duration, stream count."""
    return parse_probe(
        run(
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,pix_fmt:format=duration,size",
            "-of",
            "json",
            str(path),
        )
    )


def faststart(path: Path) -> bool:
    """True when the ``moov`` box (the index) comes before the ``mdat`` box (the pictures)."""
    with path.open("rb") as handle:
        while head := handle.read(8):
            size, kind = struct.unpack(">I4s", head)
            if size == 1:  # a 64-bit size follows
                size = struct.unpack(">Q", handle.read(8))[0]
            if kind == b"moov":
                return True
            if kind == b"mdat" or size < 8:
                return False
            handle.seek(size - 8, 1)
    return False


def motion(path: Path) -> list[int]:
    """For each frame of the video: how many blocks of the page moved in the second before.

    The page is the whole of it but the caption band, in rows whole at ``BLOCK`` px: what the
    viewer sees move, anywhere, is a change. A block moved when its mean grey level differs by
    ``STEP`` or more from a second earlier (from the first frame, in the first second); the room's
    clocks tick in a block or two, under ``CARET``.
    """
    columns, rows = WIDTH // BLOCK, PAGE_HEIGHT // BLOCK
    side = columns * rows
    marks = (
        f"crop={WIDTH}:{rows * BLOCK}:0:0,scale={columns}:{rows}:flags=area,format=gray,"
        "split[a][b];[b]tpad=start_duration=1:start_mode=clone[d];[a][d]blend=all_mode=difference:shortest=1,"
        f"lut=y='if(gte(val,{STEP}),255,0)'"
    )
    data = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-i",
            str(path),
            "-an",
            "-vf",
            marks,
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    return [data.count(255, at * side, (at + 1) * side) for at in range(len(data) // side)]


def parse_stills(changed: list[int]) -> list[float]:
    """The length, in seconds, of every stretch in which nothing beyond a caret moved.

    ``changed[t]`` is how many blocks of frame ``t`` differ from frame ``t - FPS``. A run of ``k``
    such frames from ``a`` on says the picture held from ``a - FPS`` to ``a + k - 1``: it lasts
    ``(k + FPS - 1) / FPS`` seconds (the first run is measured against frame 0, a second less).
    """
    stills: list[float] = []
    since = 0  # the first frame of the run being counted
    for at, count in enumerate([*changed, CARET]):
        if count < CARET:
            continue
        if at > since:
            stills.append((at - since + (FPS - 1 if since else 0)) / FPS)
        since = at + 1
    return stills


def stills(path: Path) -> list[float]:
    """Every stretch of the video in which the page stood still, as its length."""
    return parse_stills(motion(path))


def parse_black(log: str) -> list[tuple[float, float]]:
    """Every black stretch of the ffmpeg log, as (start, end) in seconds."""
    return [
        (float(start), float(end))
        for start, end in re.findall(r"black_start:(\S+) black_end:(\S+)", log)
    ]


def black_runs(path: Path) -> list[tuple[float, float]]:
    """The black stretches of the raw recording: the two the claps made."""
    return parse_black(
        run(
            "ffmpeg",
            "-v",
            "info",
            "-nostdin",
            "-i",
            str(path),
            "-an",
            "-vf",
            "blackdetect=d=0.04:pix_th=0.10",
            "-f",
            "null",
            "-",
        )
    )


def origin(first: float, last: float, runs: list[tuple[float, float]]) -> float:
    """The wall clock at the raw video's zero.

    ``first`` and ``last`` are the moments the page was turned black; each black stretch's start
    is that moment on the video. The two give the zero twice: a recorder whose clock drifted
    between them would cut the wrong frames, so they have to agree within two frames.
    """
    if len(runs) < 2:
        raise ValueError(f"the recording has {len(runs)} black stretch(es), not the two claps")
    a, b = first - runs[0][0], last - runs[-1][0]
    if abs(a - b) > 2 / FPS:
        raise ValueError(f"the two claps place the video's zero {abs(a - b) * 1000:.0f} ms apart")
    return (a + b) / 2


def check(path: Path, segments: list[Cut]) -> dict:
    """The result against its promises; returns what the file is once each holds."""
    facts = probe(path)
    assert (facts["codec_name"], facts["pix_fmt"]) == ("h264", "yuv420p"), facts
    assert (facts["width"], facts["height"]) == (WIDTH, HEIGHT), facts
    assert facts["streams"] == 1, f"the file has {facts['streams']} streams: no audio belongs in it"
    assert faststart(path), "the index is not at the front of the file"
    shown = sum(segment.shown for segment in segments)
    # A piece comes out in whole frames: each may bring one more than the cut counts.
    spare = 0.5 + sum(len(segment.pieces) for segment in segments) / FPS
    assert abs(facts["duration"] - shown) <= spare, (facts["duration"], shown)
    assert facts["duration"] <= LONG, f"{facts['duration']:.1f} s is beyond {LONG} s"
    assert facts["size"] < BIG, f"{facts['size']} bytes is beyond {BIG}"
    holds = stills(path)
    longest = max(holds, default=0.0)
    assert longest <= STILL, f"the picture sits still for {longest:.2f} s"
    return {**facts, "stills": holds}
