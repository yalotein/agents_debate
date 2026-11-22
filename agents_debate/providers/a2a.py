"""``A2AProvider``: a seat played by a remote A2A 1.0 server (design 11 section 9.2, ruling B23).

AD is the client of the HTTP+JSON binding only: ``GET`` the Agent Card, ``POST
{interface}/message:send``, ``GET {interface}/tasks/{id}``, ``POST {interface}/tasks/{id}:cancel``,
each with ``A2A-Version: 1.0``. No streaming, push, gRPC, JSON-RPC, OAuth or card signatures.
Every call goes through :func:`request`: HTTPS on port 443 (``AD_A2A_ALLOW_PRIVATE=1``, for
development only, also lets plain HTTP reach a loopback or private address), the host resolved
once and the socket opened to that address, no redirect followed, at most 256 KiB read.

A turn sends the rules and the persona as the first block of one text part (A2A has no system
role), with ``messageId`` = the turn id and ``returnImmediately``, then polls the task every 3 s,
slowing to 10 s, until a final state or the deadline; at the deadline, or on ``stop()``, it
sends ``:cancel``. One retry of the send on a connection error or a 5xx, with the same
``messageId``. The speech is the text parts; anything else is dropped. The reply is untrusted
text: the engine fences it like any speech and refuses one over 64 KiB.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import socket
import ssl
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import quote, urlsplit

from agents_debate.providers.base import AgentProvider, AgentResult
from agents_debate.utils.citation_check import _resolve_http_destination

VERSION = "1.0"
MEDIA = "application/a2a+json"
CARD_PATH = "/.well-known/agent-card.json"
MAX_BYTES = 256 * 1024  # design 12 section 6
CARD_SECONDS, CONNECT_SECONDS, REQUEST_SECONDS = 5.0, 5.0, 30.0
DEADLINE_SECONDS = 300  # an a2a seat's speech deadline (design 10 section 6)
PROBE_SECONDS = 60
POLL_FIRST, POLL_MAX = 3.0, 10.0
PROBE_TEXT = "This is a connection check from agents_debate. Reply with one short sentence."
#: Task states that end a turn, and the speech outcome each one is.
ENDS = {
    "TASK_STATE_COMPLETED": None,
    "TASK_STATE_FAILED": "AGENT_FAILED",
    "TASK_STATE_CANCELED": "AGENT_CANCELED",
    "TASK_STATE_REJECTED": "AGENT_REJECTED",
    "TASK_STATE_INPUT_REQUIRED": "AGENT_NEEDS_INPUT",
    "TASK_STATE_AUTH_REQUIRED": "AGENT_AUTH",
}
HEADER_NAME = re.compile(r"^[A-Za-z0-9-]{1,64}$")
RESERVED_HEADERS = {"host", "content-type", "content-length", "connection", "a2a-version",
                    "transfer-encoding", "accept"}  # fmt: skip


class A2AError(Exception):
    """A refusal or failure with its error or speech-outcome code."""

    def __init__(self, code: str, reason: str = "") -> None:
        super().__init__(f"{code}: {reason}" if reason else code)
        self.code, self.reason = code, reason


def allow_private() -> bool:
    return os.environ.get("AD_A2A_ALLOW_PRIVATE", "").strip() == "1"


def request(
    method: str,
    url: str,
    *,
    headers: Optional[dict[str, str]] = None,
    body: Optional[dict] = None,
    seconds: float = REQUEST_SECONDS,
) -> tuple[int, Any]:
    """One HTTP exchange under the egress rules: ``(status, parsed JSON or None)``. Raises
    ``A2AError``: ``AGENT_UNREACHABLE`` for a refused, failed or redirected call,
    ``AGENT_FAILED`` for a body over 256 KiB."""
    parts, private = urlsplit(url), allow_private()
    if parts.scheme != "https" and not (private and parts.scheme == "http"):
        raise A2AError("AGENT_UNREACHABLE", "https_required")
    if not private and (parts.port or 443) != 443:
        raise A2AError("AGENT_UNREACHABLE", "port_not_allowed")
    found = _resolve_http_destination(url, allow_private_networks=private)
    if found is None:  # loopback, private, link-local, CGNAT, NAT64 or not resolvable
        raise A2AError("AGENT_UNREACHABLE", "address_not_allowed")
    host, port, address = found
    until = time.monotonic() + seconds
    sent = {"A2A-Version": VERSION, "Accept": f"{MEDIA}, application/json",
            "Connection": "close", **(headers or {})}  # fmt: skip
    data = None
    if body is not None:
        data, sent["Content-Type"] = json.dumps(body).encode(), MEDIA
    conn: http.client.HTTPConnection
    try:
        sock = socket.create_connection((address, port), timeout=CONNECT_SECONDS)
        if parts.scheme == "https":
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
            conn = http.client.HTTPSConnection(host, port)
        else:
            conn = http.client.HTTPConnection(host, port)
        sock.settimeout(until - time.monotonic())
        conn.sock = sock  # pinned: the address checked above, no second lookup
        target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        conn.request(method, target, body=data, headers=sent)
        response = conn.getresponse()
        raw = b""
        while len(raw) <= MAX_BYTES:
            if time.monotonic() > until:  # each read also waits at most `seconds`
                raise TimeoutError
            chunk = response.read(65536)
            if not chunk:
                break
            raw += chunk
        conn.close()
    except (TimeoutError, ValueError):  # ValueError: no time left to set
        raise A2AError("AGENT_TIMEOUT") from None
    except (OSError, http.client.HTTPException) as exc:
        raise A2AError("AGENT_UNREACHABLE", type(exc).__name__) from None
    if len(raw) > MAX_BYTES:
        raise A2AError("AGENT_FAILED", "too_large")
    if 300 <= response.status < 400:  # never followed
        raise A2AError("AGENT_UNREACHABLE", "redirect")
    try:
        return response.status, json.loads(raw) if raw else None
    except ValueError:
        return response.status, None


def card_url_of(url: str) -> str:
    """A bare origin names its well-known card."""
    parts = urlsplit(url)
    return url.rstrip("/") + CARD_PATH if parts.path in ("", "/") else url


def fetch_card(card_url: str) -> tuple[dict, str]:
    """The card and its SHA-256 (of the canonical JSON, so key order does not count)."""
    status, card = request("GET", card_url, seconds=CARD_SECONDS)
    if status != 200:
        raise A2AError("AGENT_UNREACHABLE", f"status_{status}")
    if not isinstance(card, dict):
        raise A2AError("AGENT_CARD_INVALID", "not_json")
    canonical = json.dumps(card, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return card, hashlib.sha256(canonical.encode()).hexdigest()


def pin(card: dict, card_url: str) -> dict[str, Optional[str]]:
    """What the store keeps from a card: the first HTTP+JSON 1.x interface on the card's host,
    and an HTTP bearer or API-key header scheme (none when the card declares none)."""
    for item in card.get("supportedInterfaces") or []:
        if not isinstance(item, dict) or item.get("protocolBinding") != "HTTP+JSON":
            continue
        if str(item.get("protocolVersion", "")).split(".")[0] == "1":
            break
    else:
        raise A2AError("AGENT_PROTOCOL_UNSUPPORTED", "no_http_json_1")
    url = item.get("url")
    if not isinstance(url, str) or urlsplit(url).hostname != urlsplit(card_url).hostname:
        raise A2AError("AGENT_CARD_INVALID", "interface_host")
    if item.get("tenant"):  # the SDK serves a tenant under its own path prefix
        url = url.rstrip("/") + "/" + quote(str(item["tenant"]), safe="")
    scheme, header = None, None
    schemes = card.get("securitySchemes") or {}
    for value in schemes.values() if isinstance(schemes, dict) else ():
        bearer = (value or {}).get("httpAuthSecurityScheme") or {}
        key = (value or {}).get("apiKeySecurityScheme") or {}
        if str(bearer.get("scheme", "")).lower() == "bearer":
            scheme, header = "bearer", "Authorization"
            break
        name = str(key.get("name", ""))
        if key.get("location") == "header" and HEADER_NAME.match(name):
            if name.lower() not in RESERVED_HEADERS:
                scheme, header = "api_key", name
                break
    else:
        if schemes:
            raise A2AError("AGENT_PROTOCOL_UNSUPPORTED", "auth")
    return {"interface_url": url.rstrip("/"), "protocol_binding": "HTTP+JSON",
            "protocol_version": str(item["protocolVersion"]), "auth_scheme": scheme,
            "auth_header": header}  # fmt: skip


def fernet() -> Any:
    from cryptography.fernet import Fernet

    key = os.environ.get("AD_SECRET_KEY", "").strip()
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError):
        raise A2AError("INTERNAL_ERROR", "AD_SECRET_KEY") from None


def seal(credential: str) -> bytes:
    """The stored form of a remote agent's credential (design 12 section 2)."""
    return bytes(fernet().encrypt(credential.encode()))


def unseal(sealed: bytes) -> str:
    from cryptography.fernet import InvalidToken

    try:
        return str(fernet().decrypt(bytes(sealed)).decode())
    except InvalidToken:
        raise A2AError("AGENT_AUTH", "credential_unreadable") from None


@dataclass(frozen=True)
class Remote:
    """One registered agent, as a turn needs it. ``credential`` is plain only in memory."""

    interface_url: str
    auth_scheme: Optional[str] = None
    auth_header: Optional[str] = None
    credential: Optional[str] = None

    def __repr__(self) -> str:  # never the credential
        return f"Remote({self.interface_url!r})"

    def headers(self) -> dict[str, str]:
        if not self.credential:
            return {}
        if self.auth_scheme == "api_key" and self.auth_header:
            return {self.auth_header: self.credential}
        return {"Authorization": f"Bearer {self.credential}"}


def _text(parts: Any) -> str:
    return "\n".join(
        p["text"] for p in parts or () if isinstance(p, dict) and isinstance(p.get("text"), str)
    )


def _speech(task: dict) -> str:
    """The text parts of a task's artifacts, else of its final status message."""
    text = "\n".join(
        _text(a.get("parts")) for a in task.get("artifacts") or [] if isinstance(a, dict)
    )
    if not text.strip():
        text = _text(((task.get("status") or {}).get("message") or {}).get("parts"))
    return text.strip()


class A2AProvider(AgentProvider):
    """The runner binds :attr:`remote` (with the opened credential) and :attr:`turn` (the open
    turn row). Unbound, every call fails ``AGENT_NOT_VERIFIED``. A debate stop reaches
    :meth:`stop` through the engine, and the poll loop then cancels the remote task."""

    def __init__(self, **_ignored: object) -> None:
        self.remote: Optional[Remote] = None
        self.turn: Optional[Callable[[], dict]] = None
        self.deadline_s: float = DEADLINE_SECONDS
        self._stopped = threading.Event()

    def get_name(self) -> str:
        return "a2a"

    def is_available(self) -> bool:
        return self.remote is not None

    def stop(self) -> None:
        """A debate stop: the poll loop sends ``:cancel`` for the task in flight."""
        self._stopped.set()

    def call_agent(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ) -> AgentResult:
        if self.remote is None:
            return AgentResult(False, "", [], {}, error="AGENT_NOT_VERIFIED")
        self._stopped.clear()
        turn = self.turn() if self.turn else {}
        text = f"{system_prompt}\n\n{instruction}" if system_prompt else instruction
        message = {
            "messageId": str(turn.get("id") or uuid.uuid4()),
            "role": "ROLE_USER",
            "parts": [{"text": text}],
            "metadata": {"agents_debate": {
                "schema": "turn/1", "round": turn.get("round"), "stage": turn.get("stage"),
                "deadline_s": int(self.deadline_s), "reply_format": "text"}},
        }  # fmt: skip
        if turn.get("debate_id"):
            message["contextId"] = str(turn["debate_id"])
        started = time.monotonic()
        try:
            speech = self._exchange(message, started + self.deadline_s)
        except A2AError as exc:
            return AgentResult(False, "", [], {}, error=exc.code)
        if not speech:
            return AgentResult(False, "", [], {}, error="AGENT_FAILED")
        took = int((time.monotonic() - started) * 1000)
        return AgentResult(True, speech, [], {"kind": "a2a"}, duration_ms=took)

    def _exchange(self, message: dict, until: float) -> str:
        assert self.remote is not None
        base, headers = self.remote.interface_url, self.remote.headers()
        body = {
            "message": message,
            "configuration": {"acceptedOutputModes": ["text/plain"], "returnImmediately": True},
        }
        for attempt in (1, 2):  # one retry before a task id is known, same messageId
            try:
                status, answer = request("POST", base + "/message:send", headers=headers, body=body)
            except A2AError as exc:
                if (
                    exc.code != "AGENT_UNREACHABLE"
                    or attempt == 2
                    or exc.reason
                    in ("https_required", "port_not_allowed", "address_not_allowed", "redirect")
                ):
                    raise
                continue
            if status < 500 or attempt == 2:
                break
        _refused(status)
        if not isinstance(answer, dict):
            raise A2AError("AGENT_FAILED", "not_json")
        if isinstance(answer.get("message"), dict):
            return _text(answer["message"].get("parts")).strip()
        task = answer.get("task")
        if not isinstance(task, dict) or not isinstance(task.get("id"), str):
            raise A2AError("AGENT_FAILED", "no_task")
        path = f"{base}/tasks/{quote(task['id'], safe='')}"
        gap = POLL_FIRST
        while True:
            state = (task.get("status") or {}).get("state")
            if state in ENDS:
                if ENDS[state]:
                    raise A2AError(str(ENDS[state]), state)
                return _speech(task)
            if time.monotonic() >= until:
                self._cancel(path, headers)
                raise A2AError("AGENT_TIMEOUT")
            if self._stopped.wait(min(gap, max(0.0, until - time.monotonic()))):
                self._cancel(path, headers)
                raise A2AError("STOPPED")
            gap = min(POLL_MAX, gap + 1.0)
            status, polled = request("GET", path, headers=headers)
            _refused(status)
            if isinstance(polled, dict):
                task = polled

    @staticmethod
    def _cancel(path: str, headers: dict[str, str]) -> None:
        try:
            request("POST", path + ":cancel", headers=headers, body={}, seconds=CONNECT_SECONDS)
        except A2AError:
            pass  # the turn ends here either way; the remote task may finish unseen


def _refused(status: int) -> None:
    if status in (401, 403):
        raise A2AError("AGENT_AUTH", f"status_{status}")
    if status >= 400:
        raise A2AError("AGENT_FAILED" if status < 500 else "AGENT_UNREACHABLE", f"status_{status}")


def probe(remote: Remote) -> tuple[bool, str]:
    """``agents.check``: one fixed turn outside any debate, 60 s. ``(True, "")`` when a text
    reply came, else ``(False, code)``."""
    provider = A2AProvider()
    provider.remote, provider.deadline_s = remote, PROBE_SECONDS
    result = provider.call_agent(PROBE_TEXT)
    return (True, "") if result.success else (False, str(result.error))
