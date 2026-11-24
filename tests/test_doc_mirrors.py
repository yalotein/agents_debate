"""A Chinese mirror keeps the outline of its source (decision D4, plan row 10.5, finding I18N-12).

Each pair has the same headings, outside code fences, at the same levels in the same order. A
missing mirror, or a heading added to one side only, fails here.
"""

import re
from itertools import zip_longest
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAIRS = [
    ("README.md", "README_zh.md"),
    ("docs/installation.md", "docs/installation_zh.md"),
    ("docs/user_guide.md", "docs/user_guide_zh.md"),
]


def _outline(path: Path) -> list[tuple[int, str]]:
    """`(level, text)` of each heading. A `#` line inside a code fence (a shell comment) is not one."""
    outline: list[tuple[int, str]] = []
    fence, last = "", None  # the open fence's marker; the line a setext underline would title
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.lstrip()
        opened = re.match(r"`{3,}|~{3,}", stripped)
        if opened and (not fence or (opened[0][0] == fence[0] and len(opened[0]) >= len(fence))):
            fence, last = "" if fence else opened[0], None
            continue
        atx = re.match(r"#{1,6}(?:\s+|$)", stripped) if not fence else None
        under = re.fullmatch(r"-+|=+", stripped) if not fence and last else None
        if atx:
            outline.append((len(atx[0].rstrip()), stripped[atx.end() :].strip()))
        elif under:
            outline.append((1 if stripped[0] == "=" else 2, last))
        last = None if (fence or atx or under or not stripped) else stripped
    return outline


def _lines(outline: list[tuple[int, str]]) -> list[str]:
    return [f"{'#' * level} {text}" for level, text in outline]


@pytest.mark.parametrize("source, mirror", PAIRS)
def test_mirror_keeps_the_headings_of_its_source(source: str, mirror: str):
    assert (ROOT / mirror).is_file(), f"{mirror} is missing: the Chinese mirror of {source}"
    expected, found = _outline(ROOT / source), _outline(ROOT / mirror)
    if [level for level, _ in expected] != [level for level, _ in found]:
        pytest.fail(
            f"{mirror} does not follow {source}: a heading is on one side only\n"
            + "\n".join(
                f"  {source}: {a or '-'}   |   {mirror}: {b or '-'}"
                for a, b in zip_longest(_lines(expected), _lines(found))
            )
        )
