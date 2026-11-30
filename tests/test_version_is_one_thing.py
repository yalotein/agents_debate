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
