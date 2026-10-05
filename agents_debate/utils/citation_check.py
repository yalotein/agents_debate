"""Bounded citation existence checks (plan 2026-10-05, M5.2).

`verified` on a Resource means an HTTP fetch confirmed the cited thing
exists; `format_valid` only means the shape looked right. This module is
the fetch half: a HEAD probe per URL with a one-byte ranged-GET fallback,
a per-debate request cap and a (5s, 5s) connect/read timeout, so a
citation-heavy debate cannot turn into a web crawl and an offline host
never blocks a speech.
"""

import os
import re
from typing import Dict, List, Optional, Tuple, Union

try:
    import requests
    from requests.exceptions import RequestException

    REQUESTS_AVAILABLE = True
except ImportError:  # engine-only installs: checking stays off, flags stay honest
    REQUESTS_AVAILABLE = False
    requests = None  # type: ignore[assignment]
    RequestException = Exception  # type: ignore[assignment,misc]

#: Per-debate budget; a citation-heavy debate must not become a crawl.
DEFAULT_MAX_CHECKS = 8
#: (connect, read) seconds — a dead host fails fast instead of wedging the speech.
DEFAULT_TIMEOUT: Tuple[int, int] = (5, 5)
#: Set to 0/false/off/no to keep `verified` False for the whole debate.
DISABLE_ENV_VAR = "AGENTS_DEBATE_CITATION_CHECK"

_ARXIV_ID_IN_TITLE = re.compile(r"(\d{4}\.\d{4,5})")


def citation_checking_enabled() -> bool:
    """Existence checks run only with `requests` installed and no kill switch."""
    if not REQUESTS_AVAILABLE:
        return False
    flag = os.environ.get(DISABLE_ENV_VAR, "1").strip().lower()
    return flag not in {"0", "false", "off", "no"}


def check_url_for_resource(resource: Dict) -> Optional[str]:
    """Map a Resource onto the URL whose existence is checked.

    DOI is the canonical locator when present (the doi.org redirect beats a
    possibly stale page URL); otherwise the raw URL. Extractor-styled
    preprint titles carry a bare arXiv id, which becomes the abs URL.
    """
    doi = resource.get("doi")
    if doi:
        return f"https://doi.org/{doi}"
    url = resource.get("url")
    if url:
        return url
    if resource.get("type") == "preprint":
        match = _ARXIV_ID_IN_TITLE.search(resource.get("title") or "")
        if match:
            return f"https://arxiv.org/abs/{match.group(1)}"
    return None


class CitationChecker:
    """Shared per-debate existence checker with a request budget.

    Every failure mode — timeout, refused connection, DNS, a checker bug at
    the call site — leaves `verified` False, so the transcript stays honest
    and the debate is never blocked by a link check.
    """

    def __init__(
        self,
        max_checks: int = DEFAULT_MAX_CHECKS,
        timeout: Union[Tuple[int, int], float] = DEFAULT_TIMEOUT,
        session: Optional[object] = None,
    ):
        if not REQUESTS_AVAILABLE:
            raise RuntimeError(
                "requests is not installed; citation existence checks need the server extra"
            )
        self.max_checks = max_checks
        self.timeout = timeout
        self.requests_sent = 0
        self._cache: Dict[str, bool] = {}
        self._session = session if session is not None else requests.Session()

    def _probe(self, url: str) -> Optional[bool]:
        """HEAD, falling back to a ranged GET on 405/501.

        Returns True/False from the final status (< 400), or None when the
        network itself failed — None and False both leave verified False.
        """
        try:
            response = self._session.head(url, timeout=self.timeout, allow_redirects=True)
            status = response.status_code
            if status in (405, 501):
                response = self._session.get(
                    url,
                    timeout=self.timeout,
                    allow_redirects=True,
                    stream=True,  # status only; never download the body
                    headers={"Range": "bytes=0-0"},
                )
                status = response.status_code
                response.close()
            return status < 400
        except RequestException:
            return None

    def check_resources(self, resources: List[Dict]) -> List[Dict]:
        """Return copies of `resources` with `verified` set from the probe.

        A resource with no checkable URL, or one arriving after the budget
        is spent, keeps verified=False — its format_valid flag still tells
        the honest, weaker story. Cache hits are free: the same URL cited
        again spends no budget.
        """
        checked = []
        for resource in resources:
            copy = dict(resource)
            url = check_url_for_resource(copy)
            if url is None or not url.startswith(("http://", "https://")):
                checked.append(copy)
                continue
            if url in self._cache:
                copy["verified"] = self._cache[url]
            elif self.requests_sent < self.max_checks:
                self.requests_sent += 1
                verified = self._probe(url) is True
                self._cache[url] = verified
                copy["verified"] = verified
            checked.append(copy)
        return checked
