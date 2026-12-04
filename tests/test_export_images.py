"""Images and tags in the Markdown outputs (design 12 section 5; J.1 SECURITY-2; I-054).

A speech, a room intervention, a source title, a claim, the judge's prose or a result's stored
Markdown may hold ``![x](address)``, ``<img src=address>`` or any other tag, written by a remote
agent. The export and ``result show --format md`` write them as text: the ``!`` stays and the
address stays a link to click, and every tag-shaped ``<`` (a letter, a slash or ``!`` after it)
becomes ``&lt;``, so a viewer of the file draws no HTML of the agent's and loads nothing from an
agent's address. The JSON export stays the data it is.
"""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from markdown_it import MarkdownIt  # rich's own Markdown reader

from agents_debate.protocol.result import Document, no_images, url_text
from agents_debate.protocol.result_markdown import markdown

from tests.test_cli_result_and_export import DEBATE_ID, FakeApi, _run, _sample_bundle

IMAGE = "![x](https://example.invalid/p.png)"
TAG = "<IMG src=https://example.invalid/q.png>"
#: An HTML reader takes ``<image>`` for ``<img>`` (the standard turns that start tag into ``img``).
IMAGE_TAG = "<image src=https://example.invalid/r.png>"
#: Elements a Markdown viewer that draws inline HTML would fetch from an agent's address (I-054).
FETCHING = (
    '<video poster="https://example.invalid/a.png">',
    '<video src="https://example.invalid/v.mp4">',
    '<svg><use href="https://example.invalid/s.svg#x" /></svg>',
    '<input type="image" src="https://example.invalid/i.png">',
    '<iframe src="https://example.invalid/f.html"></iframe>',
    '<object data="https://example.invalid/o.swf">',
    '<link href="https://example.invalid/l.css">',
    '<meta http-equiv="refresh" content="0;url=https://example.invalid/">',
    '<div style="background: url(https://example.invalid/u.png)">',
)
#: Markup that fetches nothing: written as text the same way, so it shows as typed in the file.
HARMLESS = ("<br>", "<b>bold</b>", "<em>italic</em>", "<!-- a note -->", "<!DOCTYPE html>")
#: A tag's start as an HTML reader sees one: what must never be left live in a Markdown output.
TAG_SHAPED = re.compile(r"<[A-Za-z/!]")
AS_TEXT = "\\![x](https://example.invalid/p.png)"
#: An image a Markdown viewer loads: an ``![`` preceded by an even number of backslashes.
LIVE = re.compile(r"(^|[^\\])(?:\\\\)*!\[")


def test_no_images_writes_the_bang_once_and_never_twice():
    assert (
        no_images(f"a {IMAGE} b {TAG} c")
        == f"a {AS_TEXT} b &lt;IMG src=https://example.invalid/q.png> c"
    )
    assert not LIVE.search(no_images(f"a {IMAGE} b {TAG} c"))
    # A tag is written as typed, in any case: only its ``<`` is written as text (the web app's
    # export does the same, web/src/pages/report/record.ts).
    upper = "<IMAGE src=x>"
    assert no_images(f"a {IMAGE_TAG} b {upper} c") == (
        "a &lt;image src=https://example.invalid/r.png> b &lt;IMAGE src=x> c"
    )
    # Written as text already (by the server, or by this function): left as it is.
    assert no_images(AS_TEXT) == AS_TEXT
    assert no_images("\\\\\\![x](u)") == "\\\\\\![x](u)"
    # Two backslashes are an escaped backslash in front of a live image: the image gets its own.
    assert no_images("\\\\![x](u)") == "\\\\\\![x](u)"
    assert no_images("a ![1](u) b ![2](v) ![3](w)![4](z)") == (
        "a \\![1](u) b \\![2](v) \\![3](w)\\![4](z)"
    )
    assert no_images("no image here") == "no image here"


def test_every_tag_shaped_text_is_written_as_text_fetching_or_not():
    """The list of image tags is gone: anything a Markdown viewer could draw as HTML is text."""
    for tag in (*FETCHING, *HARMLESS, "<script>alert(1)</script>"):
        written = no_images(f"a {tag} b")
        assert written == f"a {tag.replace('<', '&lt;')} b", tag  # as typed, each `<` as text
        assert not TAG_SHAPED.search(written), tag
        assert no_images(written) == written  # written once: a client that writes it again
    assert no_images("</b> </DIV> </script>") == "&lt;/b> &lt;/DIV> &lt;/script>"
    # Not tag-shaped, left as typed: a comparison, an arrow, a digit, a processing instruction.
    plain = "a < b, x <- y, 3<4, < 5, <?pi ?>"
    assert no_images(plain) == plain


def test_export_writes_images_as_text_in_speech_intervention_source_and_result(capsys, tmp_path):
    bundle = _hostile_bundle()
    with FakeApi(bundle) as api:
        code, out, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"], capsys
        )
        assert code == 0 and err == ""
        target = tmp_path / "debate.md"
        code, printed, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md", "-o", str(target)],
            capsys,
        )
        assert code == 0 and printed == "" and err == ""
    written = target.read_text(encoding="utf-8")
    assert written == out and LIVE.search(out) is None

    assert (
        f"> Remote work saves commute time. {AS_TEXT} &lt;IMG src=https://example.invalid/q.png>"
        in out
    )
    assert f"> How about time zones? {AS_TEXT}" in out  # a room intervention
    # A source title stays a link; its own brackets are escaped, so it stays one link (ADSEC-2).
    assert (
        f"- [{IMAGE.replace('[', chr(92) + '[').replace(']', chr(92) + ']')}](https://example.test/remote)"
        in out
    )
    assert f"{AS_TEXT}\n### Verdict" in out  # the result's stored Markdown, above its first heading
    assert "&lt;video poster=https://example.invalid/v.png>" in out  # a fetching element (I-054)
    assert " &lt;b>fast&lt;/b>" in out  # harmless markup shows as typed
    assert TAG_SHAPED.search(out) is None  # nothing a viewer could draw as HTML is left


def test_result_show_writes_images_as_text_from_a_stored_and_a_rendered_document(capsys):
    stored = _sample_bundle()
    stored["result"]["markdown"] = f"# Verdict\n\n{IMAGE} and {TAG}\n"
    rendered = _sample_bundle(include_markdown_field=False)
    rendered["result"]["synthesis"]["text"] = f"Decided. {IMAGE}"
    rendered["result"]["agreed"][0]["text"] += f" {IMAGE}"
    rendered["result"]["agreed"][0]["replies"][0]["text"] += f" {TAG} {IMAGE_TAG}"
    for bundle in (stored, rendered):
        with FakeApi(bundle) as api:
            code, out, err = _run(
                ["--url", api.url, "result", "show", DEBATE_ID, "--format", "md"], capsys
            )
        assert code == 0 and err == ""
        assert LIVE.search(out) is None
        assert AS_TEXT in out and "<img" not in out.lower().replace("&lt;img", "")
        assert "<image" not in out.lower()
        assert TAG_SHAPED.search(out) is None
    assert AS_TEXT in markdown(Document.model_validate(rendered["result"]))


def test_the_json_export_and_the_json_result_keep_the_text_as_it_is(capsys):
    bundle = _hostile_bundle()
    with FakeApi(bundle) as api:
        code, out, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "json"], capsys
        )
        assert code == 0 and err == ""
        speech = json.loads(out)["events"][0]["payload"]["text"]
        assert f" {IMAGE} {TAG}\n" in speech
        code, out, err = _run(
            ["--url", api.url, "result", "show", DEBATE_ID, "--format", "json"], capsys
        )
        assert code == 0 and err == ""
        assert IMAGE in json.loads(out)["markdown"]


def _hostile_bundle(**kwargs: Any) -> dict[str, Any]:
    """The sample bundle with an image in a speech, its source title, an intervention and the result."""
    bundle = _sample_bundle(**kwargs)
    speech, question = (event["payload"] for event in bundle["events"][:2])
    first, rest = speech["text"].split("\n")
    speech["text"] = (
        f"{first} {IMAGE} {TAG}\n{rest} <video poster=https://example.invalid/v.png> <b>fast</b>"
    )
    speech["evidence"] = [{"url": "https://example.test/remote", "title": IMAGE}]
    question["text"] = f"{question['text']} {IMAGE}"
    stored = bundle["result"]["markdown"]
    assert "\n## " in stored
    bundle["result"]["markdown"] = stored.replace("\n## ", f"\n{IMAGE}\n## ", 1)
    return bundle


#: A source title written to close the real link and open one of its own, with a script address
#: (ADSEC-2): a seat may write any 200 characters as a title, a remote agent included.
CLOSING_TITLE = "Read the report](javascript:alert(document.domain))"
#: One Markdown link as a viewer reads it: its text (brackets escaped, or none) and its destination.
LINK = re.compile(r"(?<!\\)\[((?:\\.|[^\]\\])*)\]\(([^)\s]*)\)")


#: An address written to end the real link and open one of its own, with a script address
#: (ADFIX-1): the footer refuses whitespace in an address now; a row stored before it did is
#: exported all the same, and the address is read as the address and nothing more.
CLOSING_URL = "https://example.org/a)[Read](javascript:alert(1)"


def test_a_source_address_cannot_end_its_link_and_open_another(capsys):
    bundle = _sample_bundle()
    bundle["events"][0]["payload"]["evidence"] = [{"url": CLOSING_URL, "title": "Report"}]
    with FakeApi(bundle) as api:
        code, out, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"], capsys
        )
    assert code == 0 and err == ""
    line = next(line for line in out.splitlines() if "https://example.org/a" in line)

    assert LINK.findall(line) == [("Report", url_text(CLOSING_URL))]  # one link, to the source
    assert "javascript:alert(1))" not in line and "[Read]" not in line
    assert line == "- [Report](https://example.org/a%29%5BRead%5D%28javascript:alert%281%29)"


def test_a_source_title_with_a_pipe_reads_as_typed(capsys):
    """R2 lenses:ADSEC-4: the title's pipe was escaped by _cell and that backslash doubled
    again, so a reader saw "A \| B" in a list item, which is no table cell and needs no escape."""
    bundle = _sample_bundle()
    bundle["events"][0]["payload"]["evidence"] = [
        {"url": "https://example.org/x", "title": "A | B comparison"}
    ]
    with FakeApi(bundle) as api:
        code, out, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"], capsys
        )
    assert code == 0 and err == ""
    line = next(line for line in out.splitlines() if "https://example.org/x" in line)

    assert line == "- [A | B comparison](https://example.org/x)"
    assert ">A | B comparison</a>" in MarkdownIt().render(line)  # as typed, to a reader


@pytest.mark.parametrize(
    "url, needle",
    [
        ("javascript:alert(1)", "javascript"),
        ("file:///etc/passwd", "/etc/passwd"),
        ("data:text/html,<script>alert(1)</script>", "data:text/html"),
        ("HTTPS://example.org/doc", None),  # http(s) in any case is kept, as on the web
    ],
)  # fmt: skip
def test_a_source_address_that_is_not_http_s_is_left_out_as_on_the_web(capsys, url, needle):
    """R2 lenses:ADSEC-3: a speech imported from an old archive keeps any address its resources
    hold, and the export wrote each as a link; the web's export keeps http(s) alone."""
    bundle = _sample_bundle()
    bundle["events"][0]["type"] = "speech.imported"
    bundle["events"][0]["payload"]["resources"] = [{"url": url, "title": "old"}]
    with FakeApi(bundle) as api:
        code, out, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"], capsys
        )
    assert code == 0 and err == ""
    links = [link for line in out.splitlines() for link in LINK.findall(line)]

    if needle is None:
        assert ("old", url_text(url)) in links
    else:
        assert needle not in out and all(needle not in address for _text, address in links)


def test_a_source_title_cannot_close_its_link_and_open_another(capsys):
    bundle = _sample_bundle()
    bundle["events"][0]["payload"]["evidence"] = [
        {"url": "https://example.org/pilot", "title": CLOSING_TITLE}
    ]
    with FakeApi(bundle) as api:
        code, out, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"], capsys
        )
    assert code == 0 and err == ""
    line = next(line for line in out.splitlines() if "https://example.org/pilot" in line)

    assert LINK.findall(line) == [
        (r"Read the report\](javascript:alert(document.domain))", "https://example.org/pilot")
    ]
    assert line == f"- [{CLOSING_TITLE.replace(']', chr(92) + ']')}](https://example.org/pilot)"
