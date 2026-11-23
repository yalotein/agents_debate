"""Images in the Markdown outputs (design 12 section 5; J.1 SECURITY-2).

A speech, a room intervention, a source title, a claim, the judge's prose or a result's stored
Markdown may hold ``![x](address)`` or ``<img src=address>``, written by a remote agent. The
export and ``result show --format md`` write them as text: the ``!`` stays and the address stays
a link to click, so a viewer of the file loads nothing from an agent's address. The JSON export
stays the data it is.
"""

from __future__ import annotations

import json
import re
from typing import Any

from agents_debate.protocol.result import Document, markdown, no_images

from tests.test_cli_result_and_export import DEBATE_ID, FakeApi, _run, _sample_bundle

IMAGE = "![x](https://example.invalid/p.png)"
TAG = "<IMG src=https://example.invalid/q.png>"
#: An HTML reader takes ``<image>`` for ``<img>`` (the standard turns that start tag into ``img``).
IMAGE_TAG = "<image src=https://example.invalid/r.png>"
AS_TEXT = "\\![x](https://example.invalid/p.png)"
#: An image a Markdown viewer loads: an ``![`` preceded by an even number of backslashes.
LIVE = re.compile(r"(^|[^\\])(?:\\\\)*!\[")


def test_no_images_writes_the_bang_once_and_never_twice():
    assert (
        no_images(f"a {IMAGE} b {TAG} c")
        == f"a {AS_TEXT} b &lt;img src=https://example.invalid/q.png> c"
    )
    assert not LIVE.search(no_images(f"a {IMAGE} b {TAG} c"))
    # ``<img`` is no prefix of ``<image>``: both names are written out, in any case, as the web
    # app's export does too (web/src/pages/report/record.ts).
    upper = "<IMAGE src=x>"
    assert no_images(f"a {IMAGE_TAG} b {upper} c") == (
        "a &lt;image src=https://example.invalid/r.png> b &lt;image src=x> c"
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
        f"> Remote work saves commute time. {AS_TEXT} &lt;img src=https://example.invalid/q.png>"
        in out
    )
    assert f"> How about time zones? {AS_TEXT}" in out  # a room intervention
    assert f"- [{AS_TEXT}](https://example.test/remote)" in out  # a source title stays a link
    assert f"{AS_TEXT}\n### Verdict" in out  # the result's stored Markdown, above its first heading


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
    speech["text"] = f"{first} {IMAGE} {TAG}\n{rest}"
    speech["evidence"] = [{"url": "https://example.test/remote", "title": IMAGE}]
    question["text"] = f"{question['text']} {IMAGE}"
    stored = bundle["result"]["markdown"]
    assert "\n## " in stored
    bundle["result"]["markdown"] = stored.replace("\n## ", f"\n{IMAGE}\n## ", 1)
    return bundle
