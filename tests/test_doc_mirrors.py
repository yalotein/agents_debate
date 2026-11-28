"""A Chinese mirror keeps the outline of its source (decision D4, plan row 10.5, finding I18N-12).

Each pair has the same headings, outside code fences, at the same levels in the same order; the
same code in its fenced blocks, line for line (a comment and the label of a diagram may be
translated); and every relative link in the mirror resolves. A missing mirror, or a heading or a
code block on one side only, fails here. Each document of a pair names the other on a line of its
own before its first section (I-064).

The install guide of a language runs what the README of that language runs (I-027): its quick
block is the README's quick start, step for step, and the block that runs the in-process engine
names no dotenv file and runs only lines the README runs.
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
FENCE = re.compile(r"`{3,}|~{3,}")
LINK = re.compile(r'!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
ELSEWHERE = re.compile(r"[a-z][a-z0-9+.-]*:", re.IGNORECASE)
#: The fence languages whose ``#`` starts a comment at the line's start or after whitespace.
COMMENTED = {"", "bash", "sh", "shell", "python", "py"}


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _scan(text: str):
    """A document, in order: ``("line", line)`` for each line outside a code fence,
    ``("heading", (level, text))`` for each heading and ``("block", (language, lines))`` for
    each fenced block."""
    # last: the line a setext underline would title
    fence, language, block, last = "", "", None, None
    for line in text.splitlines():
        stripped = line.lstrip()
        opened = FENCE.match(stripped)
        if opened and (not fence or (opened[0][0] == fence[0] and len(opened[0]) >= len(fence))):
            if fence:
                yield "block", (language, block)
                fence = ""
            else:
                fence, language, block = opened[0], stripped[opened.end() :].strip().lower(), []
            last = None
            continue
        if fence:
            block.append(line)
            continue
        yield "line", line
        atx = re.match(r"#{1,6}(?:\s+|$)", stripped)
        under = re.fullmatch(r"-+|=+", stripped) if last else None
        if atx:
            yield "heading", (len(atx[0].rstrip()), stripped[atx.end() :].strip())
        elif under:
            yield "heading", (1 if stripped[0] == "=" else 2, last)
        last = None if (atx or under or not stripped) else stripped
    if fence:  # never closed: what it holds is compared like any other block
        yield "block", (language, block)


def _outline(text: str) -> list[tuple[int, str]]:
    """``(level, text)`` of each heading. A ``#`` line inside a code fence (a shell comment) is not one."""
    return [item for kind, item in _scan(text) if kind == "heading"]


def _lines(outline: list[tuple[int, str]]) -> list[str]:
    return [f"{'#' * level} {text}" for level, text in outline]


def _code(line: str, language: str) -> str | None:
    """A line of a fenced block without what a mirror may translate: a comment, in the languages
    whose ``#`` starts one, and the text inside a diagram's quotes. None when nothing is left."""
    if language == "mermaid":
        line = re.sub(r'"[^"]*"', '""', line)
    elif language in COMMENTED:
        quote = ""
        for at, char in enumerate(line):
            if quote:
                quote = "" if char == quote else quote
            elif char in "'\"":
                quote = char
            elif char == "#" and (at == 0 or line[at - 1].isspace()):
                line = line[:at]
                break
    return line.rstrip() or None


def _blocks(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """Each fenced block as its language and its code, line for line."""
    fenced = [item[1] for item in _scan(text) if item[0] == "block"]
    return [
        (language, tuple(filter(None, (_code(line, language) for line in lines))))
        for language, lines in fenced
    ]


def _relative_links(text: str) -> list[str]:
    """The file each inline link and image outside a code fence names, without its anchor. A link
    to another site, or to a place in the same page, names none."""
    prose = (line for kind, line in _scan(text) if kind == "line")
    found = [target for line in prose for target in LINK.findall(line)]
    return [
        target.split("#", 1)[0]
        for target in found
        if not target.startswith("#") and not ELSEWHERE.match(target)
    ]


def _unresolved(text: str, folder: Path) -> list[str]:
    return [target for target in _relative_links(text) if not (folder / target).exists()]


@pytest.mark.parametrize("source, mirror", PAIRS)
def test_mirror_keeps_the_headings_of_its_source(source: str, mirror: str):
    assert (ROOT / mirror).is_file(), f"{mirror} is missing: the Chinese mirror of {source}"
    expected, found = _outline(_read(source)), _outline(_read(mirror))
    if [level for level, _ in expected] != [level for level, _ in found]:
        pytest.fail(
            f"{mirror} does not follow {source}: a heading is on one side only\n"
            + "\n".join(
                f"  {source}: {a or '-'}   |   {mirror}: {b or '-'}"
                for a, b in zip_longest(_lines(expected), _lines(found))
            )
        )


@pytest.mark.parametrize("source, mirror", PAIRS)
def test_mirror_keeps_the_code_blocks_of_its_source(source: str, mirror: str):
    expected, found = _blocks(_read(source)), _blocks(_read(mirror))
    if expected != found:
        pytest.fail(
            f"{mirror} does not run what {source} runs: a code block differs\n"
            + "\n".join(
                f"  block {n}: {source}: {a or '-'}   |   {mirror}: {b or '-'}"
                for n, (a, b) in enumerate(zip_longest(expected, found), 1)
                if a != b
            )
        )


@pytest.mark.parametrize("source, mirror", PAIRS)
def test_every_relative_link_of_a_mirror_resolves(source: str, mirror: str):
    missing = _unresolved(_read(mirror), (ROOT / mirror).parent)
    assert not missing, f"{mirror} links to what is not there: " + ", ".join(missing)


@pytest.mark.parametrize("source, mirror", PAIRS)
def test_each_document_names_its_counterpart_on_a_line_of_its_own_at_the_top(
    source: str, mirror: str
):
    """I-064: a reader of either language finds the other's document before the first section, on a
    line that is only that link, as the two READMEs do (the guides named no `_zh` file)."""
    for name, other in ((source, mirror), (mirror, source)):
        top = _read(name).split("\n## ")[0]  # everything before the first section
        alone = [
            line.strip() for line in top.splitlines()
            if re.fullmatch(r"\[[^\]]+\]\([^)]+\)", line.strip())
        ]  # fmt: skip
        assert alone and [(ROOT / name).parent / LINK.findall(line)[0] for line in alone] == [
            ROOT / other
        ], (name, alone)


#: Of one language, the README whose quick start is the steps and the guide that gives them again.
INSTALL = [("README.md", "docs/installation.md"), ("README_zh.md", "docs/installation_zh.md")]
#: The dotenv file named as a file (``.env``, ``.env.example``): not the end of ``secrets.env``.
DOTENV = re.compile(r"(?:^|[\s'\"])\.env(?:\.example)?(?:$|\s)")


def _bash(name: str) -> list[tuple[str, ...]]:
    """The code of each ``bash`` block of a document, a line for a line."""
    return [lines for language, lines in _blocks(_read(name)) if language == "bash"]


@pytest.mark.parametrize("readme, guide", INSTALL)
def test_the_install_guides_quick_block_runs_what_the_readmes_quick_start_runs(readme, guide):
    """I-027: the guide gave a second set of steps for the path the README gives: it copied
    ``.env.example`` and named no ``secrets.env``, ``provision`` or ``migrate``. The first block of
    each is the quick start, and they are the same, step for step."""
    expected, found = _bash(readme)[0], _bash(guide)[0]
    if expected != found:
        pytest.fail(
            f"{guide} does not run what {readme} runs:\n"
            + "\n".join(
                f"  {readme}: {a or '-'}   |   {guide}: {b or '-'}"
                for a, b in zip_longest(expected, found)
                if a != b
            )
        )


@pytest.mark.parametrize("readme, guide", INSTALL)
def test_the_guide_names_no_dotenv_file_and_its_in_process_block_runs_what_the_readme_runs(
    readme, guide
):
    """I-027: ``examples/quick_start.py`` is a supported path, the in-process engine and not the
    service, and it needs no dotenv file (``tests/test_quick_start_example_smoke.py`` runs it with
    none). No block of the guide copies or names ``.env``, and each line of the block that runs the
    example is a line the README runs."""
    blocks = _bash(guide)
    assert [line for lines in blocks for line in lines if DOTENV.search(line)] == []
    runs = {line for lines in _bash(readme) for line in lines}
    block = next(lines for lines in blocks if any("quick_start.py" in line for line in lines))
    assert [line for line in block if line not in runs] == []


def test_a_block_s_code_is_compared_and_only_what_is_translated_is_left_out():
    source = (
        "```bash\nrun --yes  # asks nothing\n# step one\necho '# not a comment'\n```\n\n"
        "```bash\nkeys list\n```\n"
    )
    mirror = (
        "```bash\nrun --yes  # 不询问\n# 第一步\necho '# not a comment'\n```\n\n"
        "```bash\nkeys list\n```\n"
    )
    kept = [("bash", ("run --yes", "echo '# not a comment'")), ("bash", ("keys list",))]
    assert _blocks(source) == _blocks(mirror) == kept
    for drifted in (  # each is a mirror that no longer runs what its source runs
        mirror.replace("run --yes", "run --no"),  # a command changed
        mirror.replace("not a comment", "不是注释"),  # quoted text is code, not a comment
        mirror.replace("echo", "cat"),  # a program changed
        mirror.replace("keys list\n", ""),  # a block left with nothing in it
        mirror[: mirror.index("```bash\nkeys")],  # a block on one side only
        mirror.replace("```bash", "```text"),  # the language of a block
    ):
        assert _blocks(source) != _blocks(drifted), drifted


def test_a_diagram_s_labels_may_be_translated_and_its_shape_may_not():
    source = '```mermaid\nA["Start"] --> B{"End?"}\n```\n'
    mirror = '```mermaid\nA["开始"] --> B{"结束？"}\n```\n'
    assert _blocks(source) == _blocks(mirror) == [("mermaid", ('A[""] --> B{""}',))]
    assert _blocks(source) != _blocks(mirror.replace("B{", "C{"))


def test_a_relative_link_is_a_link_outside_code_fences_and_only_that(tmp_path):
    (tmp_path / "there.md").write_text("# there\n", encoding="utf-8")
    text = (
        "[a](there.md#top) [b](gone.md) [c](https://example.test/x) [d](#top) `not a link`\n"
        "```\n[e](in-code.md)\n```\n"
    )
    assert _relative_links(text) == ["there.md", "gone.md"]
    assert _unresolved(text, tmp_path) == ["gone.md"]
