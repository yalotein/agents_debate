"""The Feishu side of the bridge: the one inbound gate, and posts that are safe and sent once.

In (design 12 section 7): every request to the bridge's one route passes ``authorize_inbound``.
In this order it checks the source (the signature over the raw body with the encrypt key, then
the verification token inside the decrypted event), the signed timestamp (within 300 s of now),
replay (an event id already seen), the chat (``FEISHU_GROUP_CHAT_ID``), the sender (a person,
not an app), the message's ``create_time`` (within 300 s; checked after the chat and the sender,
so a late message from another chat or a bot is never answered), the kind (text only) and the
size (2,000 characters, the intervention limit). A dropped message carries its reason; the reasons
in ``SILENT`` get no answer in the chat (an unproven source, a repeat, another chat, a bot), the
others are answered so the sender knows why.

Out: a text goes as a ``post`` whose elements are ``text`` tags only, so nothing in debate text
becomes a link, a mention or formatting, and ``<at`` is defused as well. A long text goes in
pieces of at most ``PIECE_BYTES`` as sent (each line escaped twice), each with a ``uuid`` made from the item and the piece
number: the same on every retry and after a restart, and Feishu keeps one message per uuid
within an hour. A piece that still fails after ``RETRIES`` is followed by a short note that
the rest is missing, so the group and the debate do not disagree in silence (EXCH-08).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import threading
import time
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.parse import quote
from urllib.request import Request

from ..faces.cli import OPENER

logger = logging.getLogger(__name__)

FRESH_S = 300
TEXT_MAX = 2000
BODY_MAX = 64 * 1024
PIECE_BYTES = 24_000  # lines as sent; with title and wrapper a request stays under Feishu's 30 KB
LINE_BYTES = 39  # a line's ``[{"tag": "text", "text": ""}]`` escaped twice, separator included
RETRIES, BACKOFF_S = 3, 1.0
SILENT = frozenset({"bad_source", "replay", "wrong_chat", "not_human"})
API = "https://open.feishu.cn/open-apis"
AT = re.compile(r"<(/?at\b)", re.IGNORECASE)
MESSAGE_ID = re.compile(r"^om_[A-Za-z0-9_-]{1,120}$")


@dataclass(frozen=True)
class Settings:
    app_id: str
    app_secret: str
    token: str  # the verification token
    encrypt_key: str
    chat_id: str
    api: str = API


@dataclass(frozen=True)
class Inbound:
    event_id: str
    message_id: str
    chat_id: str
    sender_id: str  # the sender's open_id
    sender_kind: str
    text: str
    sent_at: float


class Dropped(Exception):
    def __init__(self, reason: str, message: Inbound | None = None) -> None:
        super().__init__(reason)
        self.reason, self.message = reason, message


class Seen:
    """Event ids of the freshness window, so a repeat inside it is dropped as ``replay``."""

    def __init__(self) -> None:
        self._ids: dict[str, float] = {}
        self._lock = threading.Lock()

    def first(self, event_id: str, now: float) -> bool:
        with self._lock:
            self._ids = {k: t for k, t in self._ids.items() if now - t <= 2 * FRESH_S}
            if event_id in self._ids:
                return False
            self._ids[event_id] = now
            return True


def decrypt(encrypt_key: str, ciphertext: str) -> dict:
    """Feishu's envelope: AES-256-CBC, key = SHA-256 of the encrypt key, IV first."""
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    raw = base64.b64decode(ciphertext, validate=True)
    if len(raw) < 32 or len(raw) % 16:
        raise ValueError("bad length")
    key = hashlib.sha256(encrypt_key.encode()).digest()
    plain = Cipher(algorithms.AES(key), modes.CBC(raw[:16])).decryptor()
    padded = plain.update(raw[16:]) + plain.finalize()
    unpad = padding.PKCS7(128).unpadder()
    data = json.loads(unpad.update(padded) + unpad.finalize())
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


def _signed(raw: bytes, headers: Mapping[str, str], settings: Settings, now: float) -> None:
    named = {k.lower(): v for k, v in headers.items()}  # a proxy may lower-case the names
    stamp = named.get("x-lark-request-timestamp", "")
    nonce = named.get("x-lark-request-nonce", "")
    given = named.get("x-lark-signature", "")
    want = hashlib.sha256((stamp + nonce + settings.encrypt_key).encode() + raw).hexdigest()
    if not (stamp and nonce and hmac.compare_digest(want, given)):
        raise Dropped("bad_source")
    if not stamp.isdigit() or abs(now - int(stamp)) > FRESH_S:
        raise Dropped("stale")


def authorize_inbound(
    raw: bytes, headers: Mapping[str, str], settings: Settings, seen: Seen, now: float
) -> Inbound | dict | None:
    """The one gate: an allowed message, ``{"challenge": ...}`` for Feishu's URL check, or None
    for an event that is not a message. Raises ``Dropped`` with the reason otherwise."""
    if len(raw) > BODY_MAX:
        raise Dropped("too_large")
    try:
        outer = json.loads(raw)
        payload = decrypt(settings.encrypt_key, outer["encrypt"])
    except (ValueError, KeyError, TypeError):  # never decrypted: nobody to answer
        raise Dropped("bad_source") from None
    header: dict = payload["header"] if isinstance(payload.get("header"), dict) else {}
    token = str(header.get("token") or payload.get("token") or "")
    if not hmac.compare_digest(token.encode(), settings.token.encode()):
        raise Dropped("bad_source")
    if payload.get("type") == "url_verification":  # the encrypted body proves the key
        return {"challenge": str(payload.get("challenge", ""))}
    _signed(raw, headers, settings, now)
    if header.get("event_type") != "im.message.receive_v1":
        return None
    try:
        message, sender = payload["event"]["message"], payload["event"]["sender"]
        found = Inbound(
            event_id=str(header["event_id"]),
            message_id=str(message["message_id"]),
            chat_id=str(message.get("chat_id", "")),
            sender_id=str(sender["sender_id"]["open_id"]),
            sender_kind=str(sender.get("sender_type", "")),
            text=_text(message),
            sent_at=int(message["create_time"]) / 1000,
        )
    except (KeyError, TypeError, ValueError):
        raise Dropped("bad_source") from None
    if not seen.first(found.event_id, now):
        raise Dropped("replay", found)
    if found.chat_id != settings.chat_id:
        raise Dropped("wrong_chat", found)
    if found.sender_kind != "user":
        raise Dropped("not_human", found)
    if abs(now - found.sent_at) > FRESH_S:
        raise Dropped("stale", found)
    if message.get("message_type") != "text" or not found.text:
        raise Dropped("not_text", found)
    if len(found.text) > TEXT_MAX:
        raise Dropped("too_large", found)
    return found


def _text(message: dict) -> str:
    """The text of a text message, mention placeholders (``@_user_1``) taken out."""
    if message.get("message_type") != "text":
        return ""
    text = str(json.loads(message.get("content") or "{}").get("text", ""))
    for mention in message.get("mentions") or []:
        text = text.replace(str(mention.get("key", "")) or "\0", "")
    return " ".join(text.split())


# -- out --------------------------------------------------------------------------------------


def safe(text: str) -> str:
    """No control or format character but newline and tab; ``<at`` cannot open a mention."""
    kept = "".join(c for c in text if c in "\n\t" or unicodedata.category(c)[0] != "C")
    return AT.sub("＜\\1", kept)


def _cost(char: str) -> int:
    """Bytes one char of a ``safe`` text takes in the request: escaped in ``content``, then in
    the body (a quote or a backslash becomes four bytes, a tab three)."""
    return 4 if char in '"\\' else 3 if char == "\t" else len(char.encode())


def pieces(text: str, limit: int | None = None) -> list[str]:
    """Whole lines while they fit ``limit`` bytes as sent; a longer line is cut between chars."""
    limit = limit or PIECE_BYTES
    out: list[str] = []
    cur: list[str] = []
    size = 0
    for line in text.split("\n"):
        costs = [_cost(c) for c in line]
        while LINE_BYTES + sum(costs) > limit:
            cut, used = 0, LINE_BYTES
            while used + costs[cut] <= limit:
                used, cut = used + costs[cut], cut + 1
            out += ["\n".join(cur)] if cur else []
            out.append(line[:cut])
            line, costs, cur, size = line[cut:], costs[cut:], [], 0
        if cur and size + LINE_BYTES + sum(costs) > limit:
            out.append("\n".join(cur))
            cur, size = [], 0
        cur.append(line)
        size += LINE_BYTES + sum(costs)
    out += ["\n".join(cur)] if cur else []
    return [piece for piece in out if piece.strip()] or [""]


def piece_id(key: str, index: int | str) -> str:
    """The ``uuid`` of one piece: the same for the same item and piece, at most 50 chars."""
    return "ad" + hashlib.sha256(f"{key}:{index}".encode()).hexdigest()[:40]


def post(title: str, text: str, lang: str) -> str:
    """A ``post`` content: one paragraph per line, each a single plain ``text`` element."""
    lines = [[{"tag": "text", "text": line}] for line in text.split("\n")]
    body = {"title": safe(title)[:200], "content": lines}
    return json.dumps({"zh_cn" if lang == "zh" else "en_us": body}, ensure_ascii=False)


class Feishu:
    """Feishu's open API with the app's tenant token, cached until a minute before it ends."""

    def __init__(self, settings: Settings, sleep: Callable[[float], None] = time.sleep) -> None:
        self.settings, self.sleep = settings, sleep
        self._token: tuple[str, float] | None = None
        self._lock = threading.Lock()

    def _call(self, path: str, body: dict, token: str | None) -> dict:
        headers = {"Content-Type": "application/json; charset=utf-8"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body, ensure_ascii=False).encode()
        request = Request(self.settings.api + path, data, headers, method="POST")
        with OPENER.open(request, timeout=15) as resp:
            answer = json.loads(resp.read() or b"{}")
        return answer if isinstance(answer, dict) else {}

    def token(self) -> str:
        with self._lock:
            if self._token and self._token[1] > time.monotonic():
                return self._token[0]
            got = self._call("/auth/v3/tenant_access_token/internal",
                             {"app_id": self.settings.app_id,
                              "app_secret": self.settings.app_secret}, None)  # fmt: skip
            if got.get("code") != 0 or not got.get("tenant_access_token"):
                raise OSError(f"Feishu token refused: code {got.get('code')}")
            ttl = max(60, int(got.get("expire", 7200)) - 60)
            self._token = (str(got["tenant_access_token"]), time.monotonic() + ttl)
            return self._token[0]

    def _once(self, path: str, body: dict) -> bool:
        """One attempt; a piece is sent when Feishu answers code 0."""
        try:
            answer = self._call(path, body, self.token())
        except (OSError, ValueError) as exc:  # HTTPError and URLError are OSErrors
            logger.warning("Feishu send failed: %s", type(exc).__name__)
            return False
        if answer.get("code") == 0:
            return True
        if answer.get("code") in (99991661, 99991663, 99991668):  # the token: fetch a new one
            with self._lock:
                self._token = None
        logger.warning("Feishu refused a message: code %s", answer.get("code"))
        return False

    def _retried(self, path: str, body: dict) -> bool:
        for attempt in range(RETRIES):
            if self._once(path, body):
                return True
            if attempt + 1 < RETRIES:
                self.sleep(BACKOFF_S * (attempt + 1))
        return False

    def send(self, key: str, title: str, text: str, lang: str, incomplete: str,
             reply_to: str | None = None) -> bool:  # fmt: skip
        """Post ``text`` to the chat (or as a reply) in pieces, each sent once (see module)."""
        chat = "/im/v1/messages?receive_id_type=chat_id"
        path = chat
        if reply_to and MESSAGE_ID.match(reply_to):
            path = f"/im/v1/messages/{quote(reply_to, safe='')}/reply"
        parts = pieces(safe(text))
        for index, part in enumerate(parts):
            head = title if len(parts) == 1 else f"{title} ({index + 1}/{len(parts)})"
            body = {"msg_type": "post", "content": post(head, part, lang),
                    "uuid": piece_id(key, index)}  # fmt: skip
            if path == chat:
                body["receive_id"] = self.settings.chat_id
            if not self._retried(path, body):
                note = {
                    "msg_type": "post",
                    "content": post(title, incomplete, lang),
                    "uuid": piece_id(key, "incomplete"),
                    "receive_id": self.settings.chat_id,
                }
                self._retried(chat, note)  # fmt: skip
                return False
        return True
