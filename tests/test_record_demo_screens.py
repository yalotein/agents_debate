"""The demo walk on the screens a later build changed (``scripts/record_demo_text.py`` and
``record_demo_take.py``), without a browser.

A caption that points at a control of the interface names it as the interface does, in both
languages: the words come from the catalogue the web app renders (``web/src/<lang>.json``). A
caption that drifted from the screen, as the Chinese ones did behind a renamed label, fails here.
And the camera's scroll inside a field that scrolls on its own goes to its end, smoothly, as a
reader's does.
"""

import json
from pathlib import Path

import pytest

from scripts.record_demo_take import scroll_within
from scripts.record_demo_text import WORDS
from tests.test_record_demo import Field, Page

ROOT = Path(__file__).resolve().parents[1]

#: The shots whose caption names what the interface names: shot -> the catalogue keys of what it
#: names, read in the interface's own words of that language.
NAMED = {
    "room": ("room.stream", "ledger.panel_label"),
    "memory": ("ledger.tab_memory",),
    "followup": ("report.start_followup",),
    "followbrief": ("report.followup_edit", "report.follow_up_of"),
    "lineage": ("report.tab_lineage", "lineage.title", "lineage.not_examined"),
}


@pytest.mark.parametrize("lang", sorted(WORDS))
def test_a_caption_names_a_control_as_the_interface_does(lang):
    words = json.loads((ROOT / "web/src/locales" / f"{lang}.json").read_text())
    missing = [
        f"{shot}: {words[key]!r}"
        for shot, keys in NAMED.items()
        for key in keys
        if words[key].lower() not in WORDS[lang].captions[shot].lower()
    ]
    assert not missing, f"the {lang} captions do not name these as the interface does: {missing}"


def test_the_camera_scrolls_inside_a_field_to_its_end_the_way_a_reader_does():
    page, field = Page(), Field()
    scroll_within(page, field)
    assert field.scrolled == ["el => el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })"]
    assert page.waits == [1100]  # the smooth scroll has come to its end before the walk goes on
