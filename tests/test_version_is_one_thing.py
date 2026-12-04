"""The version is one thing in every place that names it (the release candidate, plan row R.1).

No tool keeps these in step. A bump edits, each by hand, ``pyproject.toml``, the package's
``__version__``, the ``version`` label of the ``Dockerfile`` and ``uv.lock``'s record of this
package; the gate's ``wheel`` step prints only the second. So a bump that misses one place is
green everywhere else and ships, for one, an image whose label names the version before. This
test holds the other three to ``pyproject.toml`` and names every place that disagrees.

The expected version is read from ``pyproject.toml`` and is written nowhere else: the next bump
edits the four places and no test. Two older tests keep ``0.1.0`` on purpose, each a stand-in
and not this package's version: the root folder of a made-up source archive
(``test_artifact_boundary.py``) and a canned doctor report of a stub server
(``test_am_required_preflight.py``); no reader compares either with the package.

The tag the guides name is held to it too. While ``main`` lags behind a version, the guides clone or
check out that version's tag (``--branch v0.2.0``, ``checkout v0.2.0``): a bump that leaves the old tag
there sends a reader to a tag that is not published, and a guide that names none sends a reader to
``main``. So each living guide names that one tag and no other, and so do the notes of the current
version; the notes of an earlier version name their own tag and are not read. A guide that no longer
says how a version is cloned (``main`` carrying it) is taken out of ``LIVING_GUIDES``.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from agents_debate import __version__

ROOT = Path(__file__).resolve().parents[1]

#: The ``version="..."`` line of the image's ``LABEL`` (the label runs over two lines), and no
#: other line that starts with ``version``: a line of its own, quoted, nothing after it.
LABEL_VERSION = re.compile(r'^\s*version="([^"]+)"\s*$', re.MULTILINE)
#: The guides a reader installs from, which say how a version that ``main`` does not carry yet is
#: cloned or checked out; the notes of the current version are added to them by its version.
LIVING_GUIDES = (
    "README.md",
    "README_zh.md",
    "docs/installation.md",
    "docs/installation_zh.md",
    "docs/DEPLOYMENT.md",
)
#: The tag a clone or a checkout names (``--branch v0.2.0``, ``checkout v0.2.0``).
TAGGED = re.compile(r"(?:--branch|checkout) (v\d+\.\d+\.\d+)\b")


def pyproject_version() -> str:
    with open(ROOT / "pyproject.toml", "rb") as handle:
        return tomllib.load(handle)["project"]["version"]


def dockerfile_version() -> str:
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    found = LABEL_VERSION.findall(text)
    assert len(found) == 1, f"the Dockerfile names its version label {len(found)} times, not once"
    return found[0]


def lock_version() -> str:
    with open(ROOT / "uv.lock", "rb") as handle:
        lock = tomllib.load(handle)
    (own,) = [package for package in lock["package"] if package["name"] == "agents-debate"]
    return own["version"]


def test_the_version_is_one_thing_in_every_place_that_names_it():
    expected = pyproject_version()
    places = {
        "pyproject.toml": expected,
        "agents_debate.__version__": __version__,
        "Dockerfile label": dockerfile_version(),
        "uv.lock": lock_version(),
    }
    assert places == dict.fromkeys(places, expected)


def test_the_tag_a_guide_clones_or_checks_out_is_the_package_s_version():
    expected = pyproject_version()
    notes = ROOT / f"docs/release_notes_v{expected}.md"
    guides = LIVING_GUIDES + ((str(notes.relative_to(ROOT)),) if notes.is_file() else ())
    tags = {
        name: sorted(set(TAGGED.findall((ROOT / name).read_text(encoding="utf-8"))))
        for name in guides
    }
    wrong = {name: found for name, found in tags.items() if found != [f"v{expected}"]}
    assert (
        not wrong
    ), f"each of these guides is to clone or check out v{expected} alone, and names: {wrong}"
