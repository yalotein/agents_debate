"""The built web app on the API's own origin (design 10 section 1, design 20 section 4.1).

``agents-debate serve`` serves ``web/dist`` (``pnpm -C web build``) next to ``/ad/v1``, so the
browser's session cookie and the app share one origin and no CORS exists. A file that exists is
served as it is (a Markdown guide as plain text, read in the browser); any other path that is not
under ``/ad`` or ``/am`` gets ``index.html``, where the app's router answers (the mailed-link
landings ``/workbench#/auth/...`` included). Every answer carries the headers of design 12
section 5: the CSP, ``nosniff`` and ``no-referrer``.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from ..errors import ApiError

logger = logging.getLogger(__name__)

#: ``web/dist`` of a source checkout; a wheel has none and serves the API only.
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
#: Paths that belong to an API, never to the app: an unknown one stays a JSON 404.
API_PREFIXES = ("ad/", "am/")
#: Files the browser reads as text, never downloads: a usage guide a page links (the Feishu page).
READ_AS_TEXT = {".md": "text/plain"}


def add_web(app: FastAPI, root: Path | None) -> None:
    """Serve the app from ``root``; nothing when it was not built. Add it after every route."""
    if root is None or not (root / "index.html").is_file():
        logger.info("No built web app at %s: run `pnpm -C web build` to serve it", root)
        return
    root = root.resolve()
    index = root / "index.html"

    def web_file(path: str) -> FileResponse:
        if path in ("ad", "am") or path.startswith(API_PREFIXES):
            raise ApiError("NOT_FOUND", {"object": "route"})
        found = (root / path).resolve()
        if root in found.parents and found.is_file():
            return FileResponse(found, headers=HEADERS, media_type=READ_AS_TEXT.get(found.suffix))
        return FileResponse(index, headers={**HEADERS, "Cache-Control": "no-cache"})

    app.add_api_route("/{path:path}", web_file, methods=["GET", "HEAD"], include_in_schema=False)
