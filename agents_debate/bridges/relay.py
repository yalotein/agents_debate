"""One debate followed into one Feishu group, and the group's messages into the debate.

The bridge is an ordinary client of the debate API (decision D2) with one ``sk_am_`` key of its
own: a member account of the workspace, never a model key. Out: it follows the debate's event
stream and reconnects with ``Last-Event-ID``; it posts each accepted speech and, when the
debate ends, its result (``debate-result/1`` as markdown, which says so when no synthesis was
written). After each event it saves the seq to ``state`` (when given; a write failure is logged
once and does not stop it), so a restart resumes there; the result is fetched again on the next connection when the API cannot answer.

In: a message that passed ``feishu.authorize_inbound`` is sent for its sender
(``X-AD-Sender: feishu:<open_id>``), so the API runs it as the account a workspace owner bound
to that sender, and refuses it with ``SENDER_NOT_BOUND`` when there is none. ``/pause``,
``/resume`` and ``/stop`` are the debate's controls (a host's only); any other text is an
intervention. Each acts once per Feishu event, after a restart too: the API keeps the
``Idempotency-Key: feishu:<event_id>`` with what it did. Every command
gets its result as a reply and every dropped message its reason, in the debate's language.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Iterator
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request

from ..faces.cli import OPENER, Client
from ..i18n import tr
from ..service.registry import BY_ID
from .feishu import SILENT, Dropped, Feishu, Inbound

logger = logging.getLogger(__name__)

COMMANDS = {"/pause": "debates.pause", "/resume": "debates.resume", "/stop": "debates.stop"}
ENDED = ("completed", "stopped", "failed")
RETRY_S = 5.0


class Relay:
    def __init__(self, client: Client, feishu: Feishu, workspace: str, debate: dict,
                 state: str | None = None) -> None:  # fmt: skip
        self.client, self.feishu, self.workspace, self.state = client, feishu, workspace, state
        self.state_failed = False
        self.debate_id = str(debate["id"])
        self.lang = client.lang = debate.get("language") or client.lang  # one chat, one language
        self.seats = {str(s["id"]): s for s in debate["seats"]}

    def t(self, key: str, **params: object) -> str:
        return tr(key, self.lang, **params)

    def say(self, key: str, title: str, text: str, reply_to: str | None = None) -> bool:
        incomplete = self.t("bridge.feishu.incomplete")
        return self.feishu.send(key, title, text, self.lang, incomplete, reply_to)

    def _call(self, cap_id: str, fields: dict, extra: dict | None = None) -> tuple[int, Any]:
        try:
            return self.client.call(BY_ID[cap_id], fields, self.workspace, extra)
        except (URLError, OSError):
            return 0, None

    # -- in ------------------------------------------------------------------------------------

    def dropped(self, drop: Dropped) -> None:
        """Tell the sender why, unless the reason is one nobody should be answered for."""
        if drop.reason in SILENT or drop.message is None:
            logger.info("Feishu message dropped: %s", drop.reason)
            return
        self._reply(drop.message, self.t(f"bridge.feishu.dropped.{drop.reason}"))

    def _reply(self, message: Inbound, text: str) -> None:
        self.say(f"reply:{message.event_id}", self.t("bridge.feishu.reply.title"), text,
                 reply_to=message.message_id)  # fmt: skip

    def handle(self, message: Inbound) -> None:
        """One allowed message: a command for its sender, or an intervention by them."""
        word, _, rest = message.text.partition(" ")
        extra = {"X-AD-Sender": f"feishu:{message.sender_id}",
                 "Idempotency-Key": f"feishu:{message.event_id}"}  # fmt: skip
        command = COMMANDS.get(word.lower())
        if command:
            fields = {"debate_id": self.debate_id, "note": rest.strip()[:500]}
            status, body = self._call(command, fields, extra)
            state = self.t(f"bridge.feishu.status.{body['status']}") if status == 200 else ""
            done = self.t(f"bridge.feishu.done.{word.lower()[1:]}", status=state)
        elif word.startswith("/"):
            self._reply(message, self.t("bridge.feishu.command.unknown"))
            return
        else:
            fields = {"debate_id": self.debate_id, "text": message.text}
            status, body = self._call("interventions.post", fields, extra)
            done = self.t("bridge.feishu.done.said")
        if status == 0:
            text = self.t("bridge.feishu.unreachable")
        elif status >= 400:
            text = self._refusal(message, body)
        else:
            text = done
        self._reply(message, text)

    def _refusal(self, message: Inbound, body: Any) -> str:
        error = body.get("error") if isinstance(body, dict) else None
        code = error.get("code") if isinstance(error, dict) else None
        if code == "SENDER_NOT_BOUND":
            return self.t("bridge.feishu.dropped.not_bound", open_id=message.sender_id)
        reason = str(error.get("message")) if isinstance(error, dict) else str(code)
        return self.t("bridge.feishu.refused", reason=reason)

    # -- out -----------------------------------------------------------------------------------

    def on_event(self, event: dict) -> bool:
        """Post what the group should see; True when the debate has ended and its result went."""
        seq, kind, payload = event["seq"], event["type"], event.get("payload") or {}
        if kind == "speech.accepted":
            seat = self.seats.get(str(event.get("seat_id")), {})
            stance = seat.get("stance")
            title = self.t("bridge.feishu.speech.title", name=seat.get("name", "?"),
                           stance=self.t(f"transcript.stance.{stance}") if stance else "",
                           round=event.get("round") or 0)  # fmt: skip
            self.say(f"{self.debate_id}:{seq}", title, str(payload.get("text") or ""))
        elif kind == "debate.completed":
            self.post_result(str(payload.get("status") or "failed"))
            return True
        return False

    def post_result(self, status: str) -> None:
        """The result document; OSError when the API cannot say whether there is one, so
        ``follow`` reconnects and comes back to ``debate.completed``."""
        code, body = self._call("result.get", {"debate_id": self.debate_id})
        title = self.t("bridge.feishu.result.title")
        error = body.get("error") if isinstance(body, dict) else None
        if code == 200 and isinstance(body, dict) and body.get("markdown"):
            self.say(f"{self.debate_id}:result", title, str(body["markdown"]))
        elif code == 200 or (isinstance(error, dict) and error.get("code") == "RESULT_NOT_READY"):
            text = self.t("bridge.feishu.result.none", status=status)  # say so, not nothing
            self.say(f"{self.debate_id}:result", title, text)
        else:
            raise OSError(f"the result could not be read: HTTP {code}")

    def save(self, seq: int) -> None:
        """The last seq handled, in ``state`` (written whole, then renamed into place)."""
        if not self.state:
            return
        try:
            with open(f"{self.state}.tmp", "w", encoding="utf-8") as fh:
                json.dump({"debate_id": self.debate_id, "seq": seq}, fh)
            os.replace(f"{self.state}.tmp", self.state)
        except OSError as exc:  # never into follow's reconnect loop: it would skip the exit
            if not self.state_failed:  # one line, no path: the operator knows which file
                logger.warning("The --state file could not be written (%s); a restart will "
                               "resume from an older event", exc.strerror or type(exc).__name__)  # fmt: skip
            self.state_failed = True

    def follow(self, after: int) -> int:
        """The event stream from ``after`` to ``debate.completed``, reconnecting with
        ``Last-Event-ID``; 0 when the result went, 5 when the key or debate is refused."""
        url = (f"{self.client.url}/ad/v1/w/{quote(self.workspace, safe='')}/debates/"
               f"{quote(self.debate_id, safe='')}/events/stream")  # fmt: skip
        while True:
            headers = {
                "Accept": "text/event-stream",
                "Last-Event-ID": str(after),
                "Authorization": f"Bearer {self.client.token}",
                "X-AD-Lang": self.lang,
            }
            try:  # fmt: skip
                with OPENER.open(Request(url, headers=headers), timeout=60) as stream:
                    for kind, data in frames(stream):
                        if kind == "reset":
                            break  # slow, limit or auth: come back after the last event
                        if not isinstance(data, dict) or "seq" not in data:
                            continue  # ping, presence, turn.progress
                        done = self.on_event(data)
                        after = data["seq"]
                        self.save(after)
                        if done:
                            return 0
            except HTTPError as exc:
                if exc.code in (401, 403, 404):
                    logger.warning("The event stream was refused: HTTP %s", exc.code)
                    return 5
            except (URLError, OSError, ValueError):
                pass
            time.sleep(RETRY_S)


def frames(stream: Any) -> Iterator[tuple[str, Any]]:
    """Server-sent events as ``(event, data)``; the data is JSON on one line."""
    kind, data = "message", ""
    for raw in stream:
        line = raw.decode("utf-8").rstrip("\r\n")
        if not line:
            if data:
                yield kind, json.loads(data)
            kind, data = "message", ""
        elif line.startswith("event:"):
            kind = line[6:].strip()
        elif line.startswith("data:"):
            data += line[5:].strip()
