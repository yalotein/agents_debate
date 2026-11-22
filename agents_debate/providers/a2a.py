"""``A2AProvider``: a seat played by a remote A2A 1.0 server (design 11 section 9.2, ruling B23).

AD is the client of the HTTP+JSON binding only: ``GET`` the Agent Card, ``POST
{interface}/message:send``, ``GET {interface}/tasks/{id}``, ``POST {interface}/tasks/{id}:cancel``,
each with ``A2A-Version: 1.0``. No streaming, push, gRPC, JSON-RPC, OAuth or card signatures.
Every call goes through :func:`request` and the shared egress guard (``net/egress.py``): HTTPS
on port 443, the host resolved once to a public address and the socket opened to that address,
no redirect followed, at most 256 KiB read. ``AD_A2A_ALLOW_LOOPBACK=1`` (operator environment,
tests only, off by default) admits a loopback agent, over plain HTTP too; never a private range.

A turn sends the rules and the persona as the first block of one text part (A2A has no system
role), with ``messageId`` = the turn id and ``returnImmediately``, then polls the task every 3 s,
slowing to 10 s, until a final state or the deadline; a poll that fails on the network or with
a 5xx is polled again. A turn that ends with the task still open (the deadline, ``stop()``, a
refusal, a state waiting for input or auth) sends ``:cancel``. One retry of the send on a
connection error or a 5xx, with the same ``messageId``: a remote that dedupes by it runs the
turn once, the official SDK (1.3) runs it twice. Each call ends at its wall-clock limit, never
past the turn's deadline. The speech is the text parts; anything else is dropped. The reply is
untrusted text: the engine fences it like any speech and refuses one over 64 KiB.
"""

from __future__ import annotations

import decimal
import hashlib
import http.client
import json
import os
import re
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import quote, urlsplit

from agents_debate.net import egress
from agents_debate.providers.base import AgentProvider, AgentResult

VERSION = "1.0"
MEDIA = "application/a2a+json"
CARD_PATH = "/.well-known/agent-card.json"
MAX_BYTES = 256 * 1024  # design 12 section 6
NUMBER_CHARS = 64  # a card number's digits as jsonb prints them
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
#: Of those, the states in which the remote task stays open and waits: a turn ending there
#: cancels it.
OPEN_ENDS = ("TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED")
#: Refusals of the egress rules; sending again would be refused again.
REFUSALS = ("https_required", "port_not_allowed", "address_not_allowed", "bad_url", "redirect")
HEADER_NAME = re.compile(r"^[A-Za-z0-9-]{1,64}$")
RESERVED_HEADERS = {"host", "content-type", "content-length", "connection", "a2a-version",
                    "transfer-encoding", "accept"}  # fmt: skip


#: Load caps (design 11 section 9.2): one turn in flight per agent; outbound calls at once per
#: workspace and per runner. The runner binds an agent's :func:`slots`; a turn that cannot get
#: one within its deadline fails ``AGENT_TIMEOUT``. ``agents.check``'s probe runs outside them.
# shortcut: the caps count within one runner process; two runners on one workspace can each
# reach them. Upgrade to a count in the store when a workspace runs several runners.
WORKSPACE_CALLS, RUNNER_CALLS = 4, 16
RUNNER_SLOTS = threading.Semaphore(RUNNER_CALLS)
_CAPS = threading.Lock()
_AGENT_TURNS: dict[str, threading.Semaphore] = {}
_WORKSPACE_CALLS: dict[str, threading.Semaphore] = {}


@dataclass(frozen=True)
class Slots:
    turn: threading.Semaphore  # the agent's one turn in flight
    calls: threading.Semaphore  # its workspace's outbound calls


def slots(agent_id: str, workspace: str) -> Slots:
    with _CAPS:
        return Slots(_AGENT_TURNS.setdefault(agent_id, threading.Semaphore(1)),
                     _WORKSPACE_CALLS.setdefault(workspace, threading.Semaphore(WORKSPACE_CALLS)))  # fmt: skip


class A2AError(Exception):
    """A refusal or failure with its error or speech-outcome code."""

    def __init__(self, code: str, reason: str = "") -> None:
        super().__init__(f"{code}: {reason}" if reason else code)
        self.code, self.reason = code, reason


def allow_loopback() -> bool:
    return os.environ.get("AD_A2A_ALLOW_LOOPBACK", "").strip() == "1"


def request(
    method: str,
    url: str,
    *,
    headers: Optional[dict[str, str]] = None,
    body: Optional[dict] = None,
    seconds: float = REQUEST_SECONDS,
    parse: Callable[[bytes], Any] = json.loads,
) -> tuple[int, Any]:
    """One HTTP exchange under the egress rules: ``(status, parsed JSON or None)``, all of it
    (lookup, connect, TLS, send, headers, body) within ``seconds`` of wall-clock time. Raises
    ``A2AError``: ``AGENT_UNREACHABLE`` for a refused, failed or redirected call,
    ``AGENT_TIMEOUT`` past ``seconds``, ``AGENT_FAILED`` for a body over 256 KiB, ``AGENT_AUTH``
    for a credential that is no valid header value."""
    until = time.monotonic() + seconds
    dest = _resolve(url, seconds)
    parts = urlsplit(url)
    sent = {"A2A-Version": VERSION, "Accept": f"{MEDIA}, application/json",
            "Connection": "close", **(headers or {})}  # fmt: skip
    data = None
    if body is not None:
        data, sent["Content-Type"] = json.dumps(body).encode(), MEDIA
    conn: http.client.HTTPConnection
    deadline = egress.Deadline(until)
    try:
        left = max(0.01, until - time.monotonic())
        sock = egress.connect(dest, min(CONNECT_SECONDS, left), left, deadline)
        connection = (
            http.client.HTTPSConnection if dest.scheme == "https" else http.client.HTTPConnection
        )
        conn = connection(dest.host, dest.port)
        conn.sock = sock  # pinned: the address checked above, no second lookup
        target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        conn.request(method, target, body=data, headers=sent)
        response = conn.getresponse()
        raw = b""
        while len(raw) <= MAX_BYTES:
            chunk = response.read(65536)
            if not chunk:
                break
            raw += chunk
        conn.close()
        if time.monotonic() >= until:  # the deadline ended the body early
            raise TimeoutError
    except (OSError, http.client.HTTPException, ValueError) as exc:
        if isinstance(exc, TimeoutError) or time.monotonic() >= until:
            raise A2AError("AGENT_TIMEOUT") from None
        if isinstance(exc, ValueError):  # http.client: a header value with CR/LF or not Latin-1
            raise A2AError("AGENT_AUTH", "header_value") from None
        raise A2AError("AGENT_UNREACHABLE", type(exc).__name__) from None
    finally:
        deadline.cancel()
    if len(raw) > MAX_BYTES:
        raise A2AError("AGENT_FAILED", "too_large")
    if 300 <= response.status < 400:  # never followed
        raise A2AError("AGENT_UNREACHABLE", "redirect")
    try:
        return response.status, parse(raw) if raw else None
    except ValueError:
        return response.status, None


def _resolve(url: str, seconds: float) -> egress.Destination:
    """The guard's lookup within ``seconds``."""
    try:
        return egress.resolve_within(seconds, url, allow_loopback=allow_loopback())
    except TimeoutError:
        raise A2AError("AGENT_TIMEOUT", "lookup") from None
    except egress.Refused as refused:
        raise A2AError("AGENT_UNREACHABLE", refused.reason) from None


def card_url_of(url: str) -> str:
    """A bare origin names its well-known card."""
    parts = urlsplit(url)
    return url.rstrip("/") + CARD_PATH if parts.path in ("", "/") else url


def fetch_card(card_url: str) -> tuple[dict, str]:
    """The card and its SHA-256 (of the canonical JSON, so key order does not count)."""
    status, card = request("GET", card_url, seconds=CARD_SECONDS, parse=_card_json)
    if status != 200:
        raise A2AError("AGENT_UNREACHABLE", f"status_{status}")
    if not isinstance(card, dict):
        raise A2AError("AGENT_CARD_INVALID", "not_json")
    canonical = json.dumps(card, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return card, hashlib.sha256(canonical.encode()).hexdigest()


def _card_json(raw: bytes) -> Any:
    return json.loads(raw, parse_float=_card_number)


def _card_number(text: str) -> float:
    """jsonb prints a number in full: ``1e300`` takes 301 characters there, so a card small on
    the wire could break the column's size CHECK. Its length is reckoned from the exponent,
    never by printing it."""
    parts = decimal.Decimal(text).as_tuple()
    if len(parts.digits) + abs(int(parts.exponent)) > NUMBER_CHARS:
        raise ValueError("number too long")
    return float(text)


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
    """The runner binds :attr:`remote` (with the opened credential), :attr:`turn` (the open
    turn row), :attr:`cancel` (the debate's stop, never cleared) and :attr:`slots`. Unbound, every call fails
    with :attr:`refusal` (``AGENT_NOT_VERIFIED``, or ``AGENT_AUTH`` when the runner's key does not
    open the credential). A debate stop reaches :meth:`stop` through the engine, and the poll
    loop then cancels the remote task."""

    def __init__(self, **_ignored: object) -> None:
        self.remote: Optional[Remote] = None
        self.turn: Optional[Callable[[], dict]] = None
        self.cancel: Optional[threading.Event] = None
        self.refusal = "AGENT_NOT_VERIFIED"
        self.deadline_s: float = DEADLINE_SECONDS
        self.slots: Optional[Slots] = None  # the load caps; none outside the runner
        self._stopped = threading.Event()  # this speech's interrupt, cleared per speech

    def get_name(self) -> str:
        return "a2a"

    def is_available(self) -> bool:
        return self.remote is not None

    def stop(self) -> None:
        """A debate stop: the poll loop sends ``:cancel`` for the task in flight."""
        self._stopped.set()

    def _stopping(self, wait: float = 0.0) -> bool:
        return self._stopped.wait(wait) or bool(self.cancel and self.cancel.is_set())

    def _take(self, slot: threading.Semaphore, until: float) -> None:
        """A cap's slot, waited for (no busy loop) until ``until``, or a stop."""
        while not slot.acquire(timeout=max(0.0, min(1.0, until - time.monotonic()))):
            if self._stopping():
                raise A2AError("STOPPED")
            if time.monotonic() >= until:
                raise A2AError("AGENT_TIMEOUT", "busy")

    def _call(
        self, method: str, url: str, until: float, cap: float = REQUEST_SECONDS, **options: Any
    ) -> tuple[int, Any]:
        """:func:`request` within the workspace's and the runner's call caps, never past
        ``until``."""
        held: list[threading.Semaphore] = []
        try:
            for slot in (self.slots.calls, RUNNER_SLOTS) if self.slots else ():
                self._take(slot, until)
                held.append(slot)
            return request(method, url, seconds=max(0.1, min(cap, until - time.monotonic())),
                           **options)  # fmt: skip
        finally:
            for slot in held:
                slot.release()

    def call_agent(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ) -> AgentResult:
        if self.remote is None:
            return AgentResult(False, "", [], {}, error=self.refusal)
        self._stopped.clear()
        if self._stopping():  # a debate stop that came before this speech
            return AgentResult(False, "", [], {}, error="STOPPED")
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
        if turn.get("debate_id"):  # one context per seat: two seats of one agent never mix
            message["contextId"] = f"{turn['debate_id']}:{turn.get('seat_id')}"
        started = time.monotonic()
        until, turn_slot = started + self.deadline_s, self.slots.turn if self.slots else None
        try:
            if turn_slot:
                self._take(turn_slot, until)
            try:
                speech = self._exchange(message, until)
            finally:
                if turn_slot:
                    turn_slot.release()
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
                status, answer = self._call(
                    "POST", base + "/message:send", until, headers=headers, body=body
                )
            except A2AError as exc:
                if exc.code != "AGENT_UNREACHABLE" or attempt == 2 or exc.reason in REFUSALS:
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
        try:
            task = self._poll(task, path, headers, until)
        except A2AError:  # the task is still open on the remote: it is cancelled, not left
            self._cancel(path, headers)
            raise
        state = task["status"]["state"]
        if ENDS[state]:
            raise A2AError(str(ENDS[state]), state)
        return _speech(task)

    def _poll(self, task: dict, path: str, headers: dict, until: float) -> dict:
        """The task once it is completed, failed, canceled or rejected. Raises on the deadline,
        a stop, a refusal, or a state that waits for input or auth (the task stays open)."""
        gap = POLL_FIRST
        while True:
            state = (task.get("status") or {}).get("state")
            if state in OPEN_ENDS:
                raise A2AError(str(ENDS[state]), state)
            if state in ENDS:
                return task
            if time.monotonic() >= until:
                raise A2AError("AGENT_TIMEOUT")
            if self._stopping(min(gap, max(0.0, until - time.monotonic()))):
                raise A2AError("STOPPED")
            gap = min(POLL_MAX, gap + 1.0)
            try:
                status, polled = self._call("GET", path, until, headers=headers)
                _refused(status)
            except A2AError as exc:  # a blip or a 5xx: poll again until the deadline
                if exc.code not in ("AGENT_UNREACHABLE", "AGENT_TIMEOUT") or exc.reason in REFUSALS:
                    raise
                continue
            if isinstance(polled, dict):
                task = polled

    def _cancel(self, path: str, headers: dict[str, str]) -> None:
        try:
            until = time.monotonic() + CONNECT_SECONDS
            self._call("POST", path + ":cancel", until, CONNECT_SECONDS, headers=headers, body={})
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
