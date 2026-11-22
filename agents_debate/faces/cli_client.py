"""HTTP client and credential resolution for the CLI face (design 20 section 5.2).

Split out of :mod:`agents_debate.faces.cli` to stay under the 500-line house limit;
:mod:`agents_debate.faces.cli` re-exports these symbols for callers and tests.
Nothing here imports a web framework or a database driver at module level.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from ..errors import error_body
from ..service.registry import Cap

DEFAULT_URL = "http://127.0.0.1:8010"
SESSION_FIELDS = ("user_id", "email", "expires_at")  # what sign-in prints; the token stays saved
TIMEOUT = 60


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # a redirect never carries the bearer anywhere


OPENER = build_opener(ProxyHandler({}), _NoRedirect())  # no proxy from the environment


class Client:
    """One HTTP call per capability, with the caller's bearer and reader language."""

    def __init__(self, url: str, token: str | None, lang: str) -> None:
        self.url, self.token, self.lang = url.rstrip("/"), token, lang

    def call(
        self, cap: Cap, fields: dict[str, Any], workspace: str | None, extra: dict | None = None
    ) -> tuple[int, Any]:
        method, path = cap.http  # type: ignore[misc]
        values = dict(fields)
        path = path.replace("{ws}", quote(workspace or "me", safe=""))
        for name in re.findall(r"{(\w+)}", path):
            path = path.replace(f"{{{name}}}", quote(str(values.pop(name)), safe=""))
        url, data = self.url + path, None
        if method in ("GET", "DELETE"):
            query = {k: str(v).lower() if isinstance(v, bool) else v for k, v in values.items()}
            url += f"?{urlencode(query)}" if query else ""
        else:
            data = json.dumps(values).encode()
        headers = {"Accept": "application/json", "X-AD-Lang": self.lang, **(extra or {})}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            with OPENER.open(Request(url, data, headers, method=method), timeout=TIMEOUT) as resp:
                return resp.status, _json(resp.read())
        except HTTPError as exc:
            body = _json(exc.read())
            if not (isinstance(body, dict) and isinstance(body.get("error"), dict)):
                body = error_body("INTERNAL_ERROR", self.lang, {"status": exc.code})
            return exc.code, body


def _json(raw: bytes) -> Any:
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def credentials_path() -> Path:
    return Path.home() / ".config" / "agents_debate" / "credentials.json"


def _saved(url: str) -> str | None:
    """The session ``auth login`` saved, only for the API address it was saved for."""
    try:
        saved = json.loads(credentials_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(saved, dict) or saved.get("url") != url:
        return None
    token = saved.get("access_token")
    return token if isinstance(token, str) and token else None


def _save(url: str, body: dict) -> None:
    path = credentials_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(
            {
                "url": url,
                "access_token": body["access_token"],
                **{k: body.get(k) for k in SESSION_FIELDS},
            },
            out,
        )
    path.chmod(0o600)  # a file that existed keeps its old mode on open


def _url(ns: argparse.Namespace) -> str:
    return (ns.url or os.environ.get("AGENTS_DEBATE_URL") or DEFAULT_URL).rstrip("/")


def _token(ns: argparse.Namespace, url: str, seat: bool = False) -> str | None:
    """``--api-key-stdin``, ``AGENTS_MEMORY_API_KEY``, then the saved session (design 20 5.2);
    for a ``turns`` leaf the seat token comes first."""
    if seat and os.environ.get("AGENTS_DEBATE_SEAT_TOKEN", "").strip():
        return os.environ["AGENTS_DEBATE_SEAT_TOKEN"].strip()
    if ns.api_key_stdin:
        return sys.stdin.readline().strip() or None
    return os.environ.get("AGENTS_MEMORY_API_KEY", "").strip() or _saved(url)


def client_for(ns: argparse.Namespace, lang: str, seat: bool = False) -> Client:
    url = _url(ns)
    return Client(url, _token(ns, url, seat), "en" if ns.json else lang)
