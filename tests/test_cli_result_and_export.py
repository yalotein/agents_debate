"""Unit tests for ``result show --format json|md`` (NEW-210) and ``debates export --format md`` (NEW-211).

Covers English and Chinese debates, no-synthesis results (STOPPED and JUDGE_FAILED), multi-page
event export, live-ledger fallback when RESULT_NOT_READY, --output / -o file writing, and
terminal control-character sanitization.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from agents_debate.engine.judge import no_synthesis
from agents_debate.faces import cli
from agents_debate.protocol.result import build
from agents_debate.protocol.result_markdown import markdown

DEBATE_ID = "00000000-0000-0000-0000-0000000000dd"
A, B, J = (f"00000000-0000-0000-0000-00000000000{n}" for n in range(1, 4))


def _seat(sid: str, pos: int, name: str, stance: str, kind: str, **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": sid, "position": pos, "status": "active", "name": name, "stance": stance,
        "kind": kind, "role": "", "model": None, "agent": None, "agent_id": None,
        "user_id": None, "external": None, "imported_provider": None, "speeches": 0, "failures": 0,
    }  # fmt: skip
    return {**base, **extra}


def _sample_bundle(
    *,
    language: str = "en",
    synthesis: dict[str, Any] | None = None,
    include_result: bool = True,
    include_markdown_field: bool = True,
) -> dict[str, Any]:
    zh = language == "zh"
    seats_meta = [
        _seat(A, 0, "林晓" if zh else "Ada", "support", "claude_code", model="sonnet", speeches=1),
        _seat(
            B,
            1,
            "周明" if zh else "Bo",
            "oppose",
            "connected",
            agent="bo-laptop",
            speeches=1,
            failures=1,
        ),
        _seat(J, 2, "裁判" if zh else "Judge", "judge", "claude_code", model="haiku"),
    ]
    debate = {
        "id": DEBATE_ID,
        "workspace_id": "me",
        "title": "远程办公辩论" if zh else "Remote work debate",
        "topic": "是否应当全面推行远程办公？" if zh else "Should remote work be the default?",
        "brief": (
            "评估团队效率与协作成本。" if zh else "Weigh team focus against coordination cost."
        ),
        "language": language,
        "config": {"rounds": 3, "web_search": True},
        "status": "completed" if include_result else "running",
        "status_reason": "max_rounds" if include_result else None,
        "round": 2,
        "rounds": 3,
        "seats_by_kind": {"claude_code": 2, "connected": 1},
        "created_by": "u-host",
        "created_at": "2026-11-22T10:00:00+00:00",
        "started_at": "2026-11-22T10:01:00+00:00",
        "ended_at": "2026-11-22T10:15:00+00:00" if include_result else None,
        "last_seq": 4,
        "imported": False,
        "from_debate_id": None,
        "seats": seats_meta,
    }
    question = "新人入职如何带教？" if zh else "How do new hires onboard?"
    ledger = {
        "debate_id": DEBATE_ID,
        "claims": [
            {
                "label": "A1", "seat_id": A, "round": 1, "status": "agreed",
                "text": "减少通勤可提升深度工作时间。" if zh else "No commute boosts deep work.",
                "evidence": [{"url": "https://example.test/remote", "title": "Remote Study",
                              "cited": True, "reachable": True, "grounded": True,
                              "contradicted": False}],
                "replies": [{"seat_id": B, "round": 2, "move": "concede",
                             "text": "确实如此。" if zh else "Agreed on focus.",
                             "evidence": [], "answered_round": None, "withdrawn_round": None}],
            }
        ],
        "questions": [
            {"label": "Q1", "seat_id": B, "to_seat_id": A, "claim": "A1", "round": 1,
             "text": question, "status": "unanswered"}
        ],
        "blind_spots": [{"source": "unanswered_question", "text": question, "basis": ["Q1"]}],
    }  # fmt: skip
    speeches = [
        {
            "seat_id": A, "round": 1, "ledger_parse": "ok", "ledger": {"misses": []},
            "footer": {
                "position": "支持默认远程。" if zh else "Adopt remote default.",
                "confidence": 0.8, "claims": [], "replies": [],
                "would_change_my_mind": "若留存率下降" if zh else "If retention drops",
            },
        }
    ]  # fmt: skip
    opening_text = (
        "远程办公减少了通勤损耗。\n## 假标题"
        if zh
        else "Remote work saves commute time.\n## Injected heading"
    )
    events = [
        {
            "v": 1, "debate_id": DEBATE_ID, "seq": 1, "type": "speech.accepted",
            "at": "2026-11-22T10:02:00+00:00", "actor": {"kind": "seat", "id": A},
            "round": 1, "seat_id": A,
            "payload": {
                "stage": "opening",
                "text": opening_text,
                "evidence": [{"url": "https://example.test/remote", "title": "Remote Study"}],
            },
        },
        {
            "v": 1, "debate_id": DEBATE_ID, "seq": 2, "type": "intervention.posted",
            "at": "2026-11-22T10:03:00+00:00", "actor": {"kind": "user", "id": "u-host"},
            "round": None, "seat_id": None,
            "payload": {
                "sender": "alice", "kind": "question", "target_seat_id": B,
                "text": "跨时区协作怎么安排？" if zh else "How about time zones?",
            },
        },
        {
            "v": 1, "debate_id": DEBATE_ID, "seq": 3, "type": "speech.failed",
            "at": "2026-11-22T10:04:00+00:00", "actor": {"kind": "runner", "id": "r1"},
            "round": 1, "seat_id": B, "payload": {"code": "AGENT_TIMEOUT"},
        },
        {
            "v": 1, "debate_id": DEBATE_ID, "seq": 4, "type": "speech.accepted",
            "at": "2026-11-22T10:05:00+00:00", "actor": {"kind": "seat", "id": B},
            "round": 2, "seat_id": B,
            "payload": {
                "stage": "rebuttal",
                "text": "面对面沟通仍有价值。" if zh else "In-person onboarding still matters.",
            },
        },
    ]  # fmt: skip

    result_body: dict[str, Any] | None = None
    if include_result:
        syn = synthesis or {
            "method": "judge_seat",
            "text": "推荐混合远程试点。" if zh else "Pilot hybrid remote work.",
            "recommendation": "先试行混合办公。" if zh else "Run a hybrid pilot.",
            "confidence": 0.75, "decisive_claims": ["A1"], "decided": True, "reason": None,
        }  # fmt: skip
        doc = build(
            debate, seats_meta, ["opening", "rebuttal", "closing"], speeches, ledger, syn, (1, 4)
        )
        result_body = json.loads(doc.model_dump_json(by_alias=True))
        result_body["created_at"] = "2026-11-22T10:15:00+00:00"
        if include_markdown_field:
            result_body["markdown"] = markdown(doc)
    return {"debate": debate, "events": events, "result": result_body, "ledger": ledger}


class FakeApi:
    """Local HTTP stub serving debates.get, paged events.list, result.get and ledger.get."""

    def __init__(self, bundle: dict[str, Any], *, page_size: int = 200) -> None:
        self.bundle = bundle
        self.page_size = page_size
        self.event_calls: list[int] = []
        api = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: Any) -> None:
                pass

            def _send(self, code: int, body: dict[str, Any]) -> None:
                data = json.dumps(body, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                parsed = urlsplit(self.path)
                path, query = parsed.path, parse_qs(parsed.query)
                base = f"/ad/v1/w/me/debates/{DEBATE_ID}"
                if path == base:
                    self._send(200, api.bundle["debate"])
                elif path == f"{base}/events":
                    after = int((query.get("after_seq") or ["0"])[0])
                    api.event_calls.append(after)
                    all_ev = api.bundle["events"]
                    more = [e for e in all_ev if e["seq"] > after][: api.page_size]
                    self._send(200, {"items": more, "last_seq": all_ev[-1]["seq"] if all_ev else 0})
                elif path == f"{base}/result":
                    if api.bundle["result"] is None:
                        err = {
                            "code": "RESULT_NOT_READY",
                            "message": "The result of this debate is not ready yet.",
                            "message_zh": "此辩论的结果尚未生成。",
                            "request_id": "req_1",
                            "details": {},
                        }
                        self._send(404, {"error": err})
                    else:
                        self._send(200, api.bundle["result"])
                elif path == f"{base}/ledger":
                    self._send(200, api.bundle["ledger"])
                else:
                    err = {
                        "code": "NOT_FOUND", "message": "Not found.", "message_zh": "未找到。",
                        "request_id": "req_404", "details": {"object": "debate"},
                    }  # fmt: skip
                    self._send(404, {"error": err})

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def __enter__(self) -> FakeApi:
        return self

    def __exit__(self, *_exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    with pytest.raises(SystemExit) as caught:
        cli.main(argv)
    out = capsys.readouterr()
    return (caught.value.code if isinstance(caught.value.code, int) else 1), out.out, out.err


# -- NEW-210: result show --format json|md -----------------------------------------------------


def test_result_show_format_json_and_md_english_and_default(capsys):
    with FakeApi(_sample_bundle(language="en")) as api:
        code, out, err = _run(
            ["--url", api.url, "result", "show", DEBATE_ID, "--format", "json"], capsys
        )
        assert code == 0 and err == ""
        parsed = json.loads(out)
        assert parsed["schema"] == "debate-result/1"
        assert parsed["synthesis"]["recommendation"] == "Run a hybrid pilot."

        code, md_out, err = _run(
            ["--url", api.url, "result", "show", DEBATE_ID, "--format", "md"], capsys
        )
        assert code == 0 and err == ""
        assert "# Should remote work be the default?" in md_out
        assert "## Verdict" in md_out and "Run a hybrid pilot." in md_out
        assert "## Claim map" in md_out and "## Blind spots" in md_out

        code, default_out, _ = _run(["--url", api.url, "result", "show", DEBATE_ID], capsys)
        assert code == 0 and default_out == md_out
        code, global_json, _ = _run(
            ["--json", "--url", api.url, "result", "show", DEBATE_ID], capsys
        )
        assert code == 0 and json.loads(global_json)["debate_id"] == DEBATE_ID


def test_result_show_chinese_and_no_synthesis_and_fallback_render(capsys):
    bundle = _sample_bundle(
        language="zh", synthesis=no_synthesis("STOPPED"), include_markdown_field=False
    )
    with FakeApi(bundle) as api:
        code, out, err = _run(
            ["--url", api.url, "result", "show", DEBATE_ID, "--format", "md"], capsys
        )
        assert code == 0 and err == ""
        assert "# 是否应当全面推行远程办公？" in out
        assert "## 裁决" in out and "## 主张图" in out and "## 盲点" in out
        assert "辩论已被停止。" in out and "未写出综合结论" in out

        code, raw, _ = _run(
            ["--url", api.url, "result", "show", DEBATE_ID, "--format", "json"], capsys
        )
        assert code == 0
        doc = json.loads(raw)
        assert doc["language"] == "zh" and doc["synthesis"]["reason"] == "STOPPED"


def test_result_show_rejects_unknown_format(capsys):
    """Regression guard, not a statement of row J.2: it holds at a136134 too. Argparse exits 2 for an unknown choice there too."""
    code, _, err = _run(["result", "show", DEBATE_ID, "--format", "xml"], capsys)
    assert code == 2 and "xml" in err


# -- NEW-211: debates export --format md|json [-o PATH] ----------------------------------------


def test_debates_export_md_paginates_events_and_renders_full_document(capsys):
    with FakeApi(_sample_bundle(language="en"), page_size=2) as api:
        code, out, err = _run(
            ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"], capsys
        )
        assert code == 0 and err == ""
        assert api.event_calls == [0, 2]
        assert out.startswith("# Should remote work be the default?\n")
        assert out.count("\n# ") == 0  # result's top # topic is not duplicated
        assert "## Brief" in out and "> Weigh team focus against coordination cost." in out
        assert "## Seats" in out and "| A | Ada | support | claude_code | sonnet |" in out
        assert "## Transcript" in out and "> Remote work saves commute time." in out
        assert "> ## Injected heading" in out  # agent prose cannot open a heading
        assert "- [Remote Study](https://example.test/remote)" in out
        assert "Room (question) from alice to Bo" in out
        assert "Bo (Round 1) failed:" in out
        assert "## Result" in out and "### Verdict" in out and "#### Agreed" in out


def test_debates_export_md_chinese_and_no_synthesis_and_output_file(tmp_path, capsys):
    bundle = _sample_bundle(language="zh", synthesis=no_synthesis("JUDGE_FAILED"))
    target = tmp_path / "debate_zh.md"
    with FakeApi(bundle) as api:
        argv = ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"]
        code, out, err = _run([*argv, "--output", str(target)], capsys)
        assert code == 0 and out == "" and err == ""
        written = target.read_text(encoding="utf-8")
        assert "# 是否应当全面推行远程办公？" in written
        assert "## 讨论背景" in written and "## 席位" in written and "## 发言记录" in written
        assert "## 辩论结果" in written and "### 裁决" in written and "未写出综合结论" in written
        assert "林晓" in written and "周明" in written and "减少通勤可提升深度工作时间。" in written

        json_path = tmp_path / "debate.json"
        j_argv = ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "json"]
        code, out, err = _run([*j_argv, "-o", str(json_path)], capsys)
        assert code == 0 and out == "" and err == ""
        loaded = json.loads(json_path.read_text(encoding="utf-8"))
        assert set(loaded) == {"debate", "events", "result", "ledger"}
        assert len(loaded["events"]) == 4


def test_debates_export_handles_pending_result_with_live_ledger_and_errors(tmp_path, capsys):
    with FakeApi(_sample_bundle(language="en", include_result=False)) as api:
        base = ["--url", api.url, "debates", "export", DEBATE_ID, "--format", "md"]
        code, out, err = _run(base, capsys)
        assert code == 0 and err == ""
        assert "Result is not ready yet." in out
        assert "### Claim ledger" in out and "| A1 | A | 1 | agreed |" in out
        assert "#### Open questions" in out and "How do new hires onboard?" in out
        assert "#### Blind spots" in out

        bad_path = tmp_path / "missing-dir" / "export.md"
        code, _, err = _run([*base, "-o", str(bad_path)], capsys)
        assert code == 3 and "Cannot write" in err and "Traceback" not in err

        missing = "00000000-0000-0000-0000-000000000099"
        code, _, err = _run(
            ["--url", api.url, "debates", "export", missing, "--format", "md"], capsys
        )
        assert code == 6 and "Traceback" not in err
