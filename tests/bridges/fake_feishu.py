"""A local fake of Feishu's open API and event push, for the bridge tests (throwaway values).

Served on a loopback port: the tenant token route and the two message routes (send to a chat,
reply to a message). Like Feishu, a ``uuid`` already seen gives back the message it made and
adds none (one message per uuid within an hour). ``fail`` maps a uuid to how many of its first
attempts answer HTTP 500, to drive the bridge's retries. ``event()`` builds what Feishu pushes
to the bridge: an encrypted, signed ``im.message.receive_v1`` request.
"""

import base64
import hashlib
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from agents_debate.bridges.feishu import Settings

APP_ID, APP_SECRET = "cli_test_app", "throwaway-app-secret"
TOKEN, ENCRYPT_KEY, CHAT = "throwaway-verification-token", "throwaway-encrypt-key", "oc_testchat"


class FakeFeishu:
    def __init__(self) -> None:
        self.messages: list[dict] = []  # what the group sees, in order
        self.attempts: list[str] = []  # the uuid of every send attempt, failed ones included
        self.fail: dict[str, int] = {}
        self._by_uuid: dict[str, dict] = {}
        self._lock = threading.Lock()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args) -> None:
                pass

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                status, answer = fake.answer(self.path, self.headers, body)
                data = json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.api = f"http://127.0.0.1:{self.server.server_address[1]}/open-apis"

    def settings(self) -> Settings:
        return Settings(APP_ID, APP_SECRET, TOKEN, ENCRYPT_KEY, CHAT, api=self.api)

    def close(self) -> None:
        self.server.shutdown()

    def answer(self, path: str, headers, body: dict) -> tuple[int, dict]:
        if path == "/open-apis/auth/v3/tenant_access_token/internal":
            if (body.get("app_id"), body.get("app_secret")) != (APP_ID, APP_SECRET):
                return 200, {"code": 10014, "msg": "app secret invalid"}
            return 200, {"code": 0, "tenant_access_token": "t-throwaway", "expire": 7200}
        if headers.get("Authorization") != "Bearer t-throwaway":
            return 200, {"code": 99991663, "msg": "token invalid"}
        with self._lock:
            key = body.get("uuid", "")
            self.attempts.append(key)
            if self.fail.get(key, 0) > 0:
                self.fail[key] -= 1
                return 500, {}
            if key and key in self._by_uuid:
                return 200, {"code": 0, "data": self._by_uuid[key]}
            reply_to = path.split("/")[5] if path.endswith("/reply") else None
            made = {"message_id": f"om_{uuid.uuid4().hex}", "uuid": key, "reply_to": reply_to,
                    "receive_id": body.get("receive_id"), "msg_type": body["msg_type"],
                    "content": json.loads(body["content"])}  # fmt: skip
            self.messages.append(made)
            if key:
                self._by_uuid[key] = made
            return 200, {"code": 0, "data": made}

    def wait(self, check, seconds: float = 60.0) -> list[dict]:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            with self._lock:
                found = [m for m in self.messages if check(m)]
            if found:
                return found
            time.sleep(0.1)
        raise AssertionError(f"Feishu never got the message; it has {self.messages}")


def text_of(message: dict) -> str:
    """The title and the lines of a ``post`` message as plain text."""
    (body,) = message["content"].values()
    lines = ["".join(e["text"] for e in line) for line in body["content"]]
    return "\n".join([body["title"], *lines])


def encrypt(plain: dict, key: str = ENCRYPT_KEY) -> str:
    iv = os.urandom(16)
    pad = padding.PKCS7(128).padder()
    data = pad.update(json.dumps(plain).encode()) + pad.finalize()
    enc = Cipher(algorithms.AES(hashlib.sha256(key.encode()).digest()), modes.CBC(iv)).encryptor()
    return base64.b64encode(iv + enc.update(data) + enc.finalize()).decode()


def event(text: str, sender: str = "ou_alice", *, chat: str = CHAT, kind: str = "user",
          event_id: str | None = None, sent_at: float | None = None, stamp: float | None = None,
          token: str = TOKEN, message_type: str = "text", mentions: list | None = None,
          sign_key: str = ENCRYPT_KEY) -> tuple[bytes, dict]:  # fmt: skip
    """The body and headers Feishu would push for one group message."""
    payload = {
        "schema": "2.0",
        "header": {"event_id": event_id or uuid.uuid4().hex, "token": token,
                   "event_type": "im.message.receive_v1"},
        "event": {
            "sender": {"sender_id": {"open_id": sender}, "sender_type": kind},
            "message": {"message_id": f"om_{uuid.uuid4().hex}", "chat_id": chat,
                        "create_time": str(int((sent_at or time.time()) * 1000)),
                        "message_type": message_type, "content": json.dumps({"text": text}),
                        "mentions": mentions or []},
        },
    }  # fmt: skip
    raw = json.dumps({"encrypt": encrypt(payload)}).encode()
    ts, nonce = str(int(stamp or time.time())), uuid.uuid4().hex
    sign = hashlib.sha256((ts + nonce + sign_key).encode() + raw).hexdigest()
    headers = {"X-Lark-Request-Timestamp": ts, "X-Lark-Request-Nonce": nonce,
               "X-Lark-Signature": sign, "Content-Type": "application/json"}  # fmt: skip
    return raw, headers
