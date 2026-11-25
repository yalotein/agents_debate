"""The take of a demo recording: the pointer, what drives the page for the camera, and the marks
that split the walk into shots.

``record_demo_walk.py`` moves the page with ``Hand``, ``typing``, ``hold``, ``scroll_to`` and
``scroll_within``, and marks a shot at each step with ``Take``: a stretch of the recording with
one caption. A ``Take.rest`` in a shot is a wait for the page, which ``record_demo_cut`` leaves
out of the video. Nothing here opens a browser: the tests drive ``Take`` with a page that only
waits.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass

WIDTH = 1440
PAGE_HEIGHT = 844  # the page, as recorded
STILL = 4.0  # seconds the picture may sit still on screen, at most
REST = 0.4  # seconds a rest stops short of the target: a rest is a still stretch
GAP = 0.5  # seconds a wait must last to be left out of the video
FRAME_MS = 40  # a frame of the recording, in milliseconds
TOP = 120  # px at the page's top that the app's bar, or the room's strip, may keep over the page

#: A stretch of time: where it starts and how long it is.
Span = tuple[float, float]


@dataclass(frozen=True)
class Shot:
    """A stretch of the recording between two marks, with one caption (``Take.shot``)."""

    key: str
    start: float  # the wall clock at its first mark, in seconds
    end: float
    fit: float  # the seconds it may take on screen
    rests: tuple[Span, ...] = ()  # its waits for the page (``Take.rest``), on the wall clock


def taken(rests: list[Span]) -> float:
    """The seconds of the waits that the cut leaves out: those that lasted ``GAP`` or more."""
    return sum(ended - began for began, ended in rests if ended - began >= GAP)


SCROLL = """selector => {
    const top = document.querySelector(selector).getBoundingClientRect().top + scrollY - 96;
    scrollTo({ top, behavior: 'smooth' });
}"""

#: Scrolls inside an element with a scroll of its own (a field, a panel), smoothly, to its end.
TO_END = "el => el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })"

#: An arrow, drawn in the page, where the pointer is: the page's own pointer is not recorded. It
#: is put in every document the context opens (``context.add_init_script``) and moved by ``Hand``.
POINTER = """(() => {
  const install = () => {
    if (!document.body || document.getElementById('demo-hand')) return;
    const hand = document.createElement('div');
    hand.id = 'demo-hand';
    hand.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;'
      + 'will-change:transform;transform:translate(-60px,-60px)';
    hand.innerHTML = '<svg width="24" height="28" viewBox="0 0 24 28">'
      + '<path d="M4 3 L4 21.5 L9 17 L12.5 25 L16 23.5 L12.5 15.5 L19.5 15.5 Z" '
      + 'fill="#1A1A1A" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round"/></svg>';
    document.body.appendChild(hand);
  };
  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', install);
  else install();
})()"""

#: Puts the arrow's tip (4 px into its box) at ``x``, ``y``.
AT = """([x, y]) => {
  document.getElementById('demo-hand').style.transform = `translate(${x - 4}px, ${y - 3}px)`;
}"""


#: Scrolls the page, at once, until the element is in the middle of it.
CENTRE = "el => el.scrollIntoView({block: 'center'})"


class Hand:
    """The pointer. It glides to what it clicks, so the viewer sees where each action lands.

    The arrow it moves is the page's (``POINTER``): moving it is a call to the page that costs a
    millisecond, where the browser's own pointer would be one that costs half a second.
    """

    def __init__(self, page) -> None:
        self.page, self.at = page, (WIDTH / 2, PAGE_HEIGHT / 2)

    def glide(self, x: float, y: float, seconds: float = 0.45) -> None:
        (x0, y0), steps = self.at, max(8, int(seconds * 60))
        for step in range(1, steps + 1):
            share = step / steps
            ease = share * share * (3 - 2 * share)
            self.page.evaluate(AT, [x0 + (x - x0) * ease, y0 + (y - y0) * ease])
            self.page.wait_for_timeout(seconds * 1000 / steps)
        self.at = (x, y)

    def to(self, locator, seconds: float = 0.45) -> None:
        """Glides to the middle of ``locator``, brought into view first.

        An element the page keeps at its top is in view and out of reach at once: the app's bar,
        and in a room the turn strip, stay over it, and the click lands on them. So whatever sits
        within ``TOP`` of the top is brought into the middle of the page first.
        """
        locator.scroll_into_view_if_needed()
        box = locator.bounding_box()
        if box["y"] < TOP:
            locator.evaluate(CENTRE)
            box = locator.bounding_box()
        self.glide(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, seconds)

    def click(self, locator, seconds: float = 0.45) -> None:
        self.to(locator, seconds)
        self.page.mouse.click(*self.at)

    def drift(self, seconds: float = 0.5) -> None:
        """Moves a little, as a hand does while it waits for the page: a shot that opens with a
        wait must not run on from the one before as one still picture."""
        x, y = self.at
        self.glide(x - 80 if x > WIDTH / 2 else x + 80, y - 28, seconds)


class Take:
    """Marks the shots as the walk goes: each is the time between two marks, with one caption.

    A shot that did less than its target rests on its last picture until all but ``REST`` of the
    target has passed without a wait, so the viewer can read it; a slower one is sped up to the
    target by the cut. Either way every shot is on screen for about the same time, whatever the
    machine and however long the page kept it waiting.
    """

    def __init__(self, captions: dict[str, str], page) -> None:
        self.captions, self.page, self.shots, self.open = captions, page, [], None
        self.waits: list[Span] = []  # every ``rest``, (began, ended) on the wall clock

    @contextmanager
    def shot(self, key: str, fit: float = STILL):
        """A shot named ``key`` (its caption) that takes about ``fit`` seconds on screen."""
        self.mark()
        self.captions[key]  # a name without a caption fails here, not after the recording
        self.open = (key, time.time(), fit)
        yield
        self.mark()

    @contextmanager
    def rest(self):
        """A wait for the page, a load, a speech or a verdict: the cut leaves it out of the
        video. What the page did while it was waited for is not shown, only what came before
        and what follows."""
        began = time.time()
        yield
        self.waits.append((began, time.time()))

    def mark(self) -> None:
        """Closes the open shot, if any, after its rest."""
        if self.open:
            key, start, fit = self.open
            rests = tuple(wait for wait in self.waits if wait[0] >= start)
            left = fit - REST - (time.time() - start - taken(rests))
            if left > 0:
                self.page.wait_for_timeout(left * 1000)
            self.shots.append(Shot(key, start, time.time(), fit, rests))
            self.open = None


def hold(page, seconds: float) -> None:
    """Lets the picture rest, so that the viewer can read it."""
    page.wait_for_timeout(seconds * 1000)


def typing(page, hand: Hand, locator, text: str, delay: int) -> None:
    """Clicks ``locator`` and types ``text`` into it, ``delay`` ms a character.

    As many characters as a frame of the video shows go in at once: on screen it is the same
    typing, and it costs the page one call a frame instead of two a character.
    """
    hand.click(locator)
    locator.fill("")
    per = max(1, round(FRAME_MS / delay))
    for at in range(0, len(text), per):
        page.keyboard.insert_text(text[at : at + per])
        page.wait_for_timeout(delay * per)


def scroll_to(page, selector: str) -> None:
    """Scrolls the way a reader does, until ``selector`` sits under the page header."""
    page.evaluate(SCROLL, selector)
    page.wait_for_timeout(1100)


def scroll_within(page, locator) -> None:
    """Scrolls inside ``locator``, an element with a scroll of its own (a field, a panel), the way
    a reader does, to its end."""
    locator.evaluate(TO_END)
    page.wait_for_timeout(1100)
