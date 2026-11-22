"""Bounded citation existence checks (plan 2026-10-05, M5.2).

`verified` on a Resource is tri-state (DISC-10): True or False only after
the URL answered (below 400 or not), None for "not checked" (the speech's
budget was spent or the probe hit a network error); `format_valid` only
means the shape looked right. This module is the fetch half: a HEAD probe
per URL with a one-byte ranged-GET fallback, a per-speech request cap and a
(5s, 5s) connect/read timeout, so a citation-heavy debate cannot turn into a
web crawl and an offline host never blocks a speech. Probes run concurrently (small bounded pool), so a
multi-citation speech pays one probe latency, not the sum.
"""

import ipaddress
import http.client
import os
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Protocol, Tuple, Union, cast
from urllib.parse import urljoin, urlsplit

from agents_debate.net import egress

try:
    import requests
    from requests.exceptions import RequestException

    REQUESTS_AVAILABLE = True
except ImportError:  # engine-only installs: checking stays off, flags stay honest
    REQUESTS_AVAILABLE = False
    requests = None  # type: ignore[assignment]
    RequestException = Exception  # type: ignore[assignment,misc]

#: Per-speech budget (design 11 section 5: 4 link checks per speech).
DEFAULT_MAX_CHECKS = 4
#: (connect, read) seconds — a dead host fails fast instead of wedging the speech.
DEFAULT_TIMEOUT: Tuple[int, int] = (5, 5)
#: Seconds a host name's lookup may take; ``getaddrinfo`` itself has no timeout.
LOOKUP_SECONDS = 5.0
#: Concurrent probe bound — parallel latency win without an unbounded fan-out.
DEFAULT_MAX_WORKERS = 4
#: Set to 0/false/off/no to keep `verified` False for the whole debate.
DISABLE_ENV_VAR = "AGENTS_DEBATE_CITATION_CHECK"

_ARXIV_ID_IN_TITLE = re.compile(r"(\d{4}\.\d{4,5})")


class _Response(Protocol):
    status_code: int
    headers: Any

    def close(self) -> None: ...


class _RequestSession(Protocol):
    trust_env: bool

    def head(self, url: str, **kwargs: Any) -> _Response: ...

    def get(self, url: str, **kwargs: Any) -> _Response: ...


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
    if isinstance(url, str) and url:
        return url
    if resource.get("type") == "preprint":
        title = resource.get("title")
        match = _ARXIV_ID_IN_TITLE.search(title if isinstance(title, str) else "")
        if match:
            return f"https://arxiv.org/abs/{match.group(1)}"
    return None


def _is_public_http_url(url: str) -> bool:
    """Reject non-public destinations before citation probes (SSRF boundary)."""
    return _resolve_http_destination(url) is not None


def _resolve_http_destination(
    url: str, allow_private_networks: bool = False
) -> Optional[Tuple[str, int, str]]:
    """Resolve once through the shared egress guard: (origin host, port, numeric address).

    The default transport dials the returned numeric address directly, avoiding a second DNS
    lookup between the check and the socket. ``allow_private_networks`` admits a loopback
    fixture only (any port); private and every other non-public range stay refused.
    """
    try:
        found = egress.resolve_within(
            LOOKUP_SECONDS, url, schemes=("http", "https"), allow_loopback=allow_private_networks
        )
    except (egress.Refused, TimeoutError):
        return None
    return found.host, found.port, found.address


class _PinnedResponse:
    """Small response facade matching the checker’s requests-like protocol."""

    def __init__(
        self,
        response: http.client.HTTPResponse,
        connection: http.client.HTTPConnection,
        deadline: egress.Deadline,
    ):
        self.status_code = response.status
        self.headers = response.headers
        self._response = response
        self._connection = connection
        self._deadline = deadline

    def close(self) -> None:
        self._deadline.cancel()
        self._response.close()
        self._connection.close()


class _PinnedSession:
    """Minimal HTTP transport that connects only to the validated numeric IP."""

    trust_env = False

    def head(self, url: str, **kwargs: Any) -> _Response:
        return self._request("HEAD", url, **kwargs)

    def get(self, url: str, **kwargs: Any) -> _Response:
        return self._request("GET", url, **kwargs)

    @staticmethod
    def _request(
        method: str,
        url: str,
        *,
        timeout: Union[Tuple[Union[int, float], Union[int, float]], float],
        pinned_address: str,
        headers: Optional[Dict[str, str]] = None,
        **_: Any,
    ) -> _Response:
        parsed = urlsplit(url)
        host = parsed.hostname
        if parsed.scheme not in {"http", "https"} or not host:
            raise ValueError("citation probe URL must be HTTP(S)")
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        try:
            ipaddress.ip_address(host.split("%", 1)[0])
            origin_host = host.split("%", 1)[0]
        except ValueError:
            origin_host = host.rstrip(".").encode("idna").decode("ascii")
        if isinstance(timeout, tuple):
            connect_timeout, read_timeout = timeout
        else:
            connect_timeout = read_timeout = timeout

        connection: http.client.HTTPConnection
        if parsed.scheme == "https":
            connection = http.client.HTTPSConnection(origin_host, port, timeout=connect_timeout)
        else:
            connection = http.client.HTTPConnection(origin_host, port, timeout=connect_timeout)

        # A socket timeout bounds each recv only: the deadline ends the whole exchange (TLS
        # handshake, a slowly fed status line and headers) at one wall-clock instant.
        deadline = egress.Deadline(time.monotonic() + connect_timeout + read_timeout)
        try:
            pinned = egress.Destination(parsed.scheme, origin_host, port, pinned_address)
            connection.sock = egress.connect(pinned, connect_timeout, read_timeout, deadline)

            request_target = parsed.path or "/"
            if parsed.query:
                request_target += f"?{parsed.query}"
            request_headers = {"Connection": "close", "User-Agent": "agents-debate-citation-check"}
            request_headers.update(headers or {})
            connection.request(method, request_target, headers=request_headers)
            return _PinnedResponse(connection.getresponse(), connection, deadline)
        except BaseException:
            deadline.cancel()
            connection.close()
            raise


class CitationChecker:
    """Shared per-debate existence checker with a per-speech request budget.

    A network failure (timeout, refused connection, TLS) leaves `verified`
    None, "not checked", never False, and the debate is never blocked by a
    link check. The cache of real answers is shared across the debate. A name
    that does not resolve, or resolves to a non-public address, is False.

    The built-in transport pins its validated DNS answer to the socket. A
    caller-supplied `session` replaces that transport; such sessions are
    intended for deterministic tests or trusted integrations and must enforce
    their own destination-pinning policy before use with untrusted URLs.
    """

    def __init__(
        self,
        max_checks: int = DEFAULT_MAX_CHECKS,
        timeout: Union[Tuple[Union[int, float], Union[int, float]], float] = DEFAULT_TIMEOUT,
        session: Optional[_RequestSession] = None,
        allow_private_networks: bool = False,
    ):
        if not REQUESTS_AVAILABLE:
            raise RuntimeError(
                "requests is not installed; citation existence checks need the server extra"
            )
        if not isinstance(max_checks, int) or not 0 <= max_checks <= DEFAULT_MAX_CHECKS:
            raise ValueError(f"max_checks must be between 0 and {DEFAULT_MAX_CHECKS}")
        timeout_values: Tuple[Union[int, float], ...]
        if isinstance(timeout, tuple):
            timeout_values = timeout
        elif isinstance(timeout, (int, float)):
            timeout_values = (timeout, timeout)
        else:
            timeout_values = ()
        if len(timeout_values) != 2 or any(
            not isinstance(value, (int, float)) or not 0 < value <= 30 for value in timeout_values
        ):
            raise ValueError(
                "citation timeout values must be greater than 0 and at most 30 seconds"
            )
        self.max_checks = max_checks
        self.timeout = timeout
        # Admits a loopback test fixture only (net/egress.py); never set from a
        # debate. Production callers keep the fail-closed default.
        self.allow_private_networks = allow_private_networks
        self.requests_sent = 0
        self._cache: Dict[str, bool] = {}
        if session is not None:
            self._session = session
        else:
            assert requests is not None
            # Do not let Requests, ambient proxies, or a second DNS lookup
            # choose a destination after the SSRF check. This transport keeps
            # the URL hostname for Host/TLS validation while dialing the
            # numeric address resolved and checked below.
            self._session = cast(_RequestSession, _PinnedSession())

    def _probe(self, url: str) -> Optional[bool]:
        """HEAD, with a ranged-GET fallback and validated manual redirects.

        Returns True/False from the final status (< 400), or None when the
        network itself failed: then `verified` is None, "not checked".
        """
        try:
            current_url = url
            for _ in range(6):  # initial request plus at most five redirects
                if isinstance(self._session, _PinnedSession):
                    destination = _resolve_http_destination(
                        current_url, allow_private_networks=self.allow_private_networks
                    )
                    if destination is None:
                        return False
                    pinned_address = destination[2]
                    response = self._session.head(
                        current_url,
                        timeout=self.timeout,
                        allow_redirects=False,
                        pinned_address=pinned_address,
                    )
                else:
                    if not self.allow_private_networks and not _is_public_http_url(current_url):
                        return False
                    pinned_address = None
                    response = self._session.head(
                        current_url, timeout=self.timeout, allow_redirects=False
                    )
                if response.status_code in (405, 501):
                    response.close()
                    get_kwargs: Dict[str, Any] = {
                        "timeout": self.timeout,
                        "allow_redirects": False,
                        "stream": True,  # status only; never download the body
                        "headers": {"Range": "bytes=0-0"},
                    }
                    if pinned_address is not None:
                        get_kwargs["pinned_address"] = pinned_address
                    response = self._session.get(current_url, **get_kwargs)
                status = response.status_code
                location = response.headers.get("Location")
                response.close()
                if status not in (301, 302, 303, 307, 308):
                    return status < 400
                if not location:
                    return False
                current_url = urljoin(current_url, location)
            return False
        except (RequestException, OSError, http.client.HTTPException, ssl.SSLError, ValueError):
            return None

    def check_resources(self, resources: List[Dict]) -> List[Dict]:
        """Return copies of `resources` with `verified` set from the probe.

        One call is one speech: it may send at most `max_checks` requests. A
        resource with no checkable URL keeps its flag; one past the budget,
        or whose probe hit a network error, gets verified=None ("not
        checked"). Cache hits are free: the same URL cited again spends no
        budget. Uncached URLs within the budget probe
        concurrently (bounded pool), so a speech citing several links pays
        one probe latency instead of the sum.
        """
        checked = [dict(resource) for resource in resources]

        # Pass 1: serve cache hits; collect uncached URLs still in budget.
        to_probe: Dict[str, None] = {}  # ordered de-duplicated URL set
        for copy in checked:
            # A fetch cannot rescue an explicitly malformed locator. In
            # particular, a proxy/redirect that returns HTTP 200 for an
            # invalid DOI must not promote it to the green verified badge.
            if copy.get("format_valid") is False:
                copy["verified"] = False
                continue
            url = check_url_for_resource(copy)
            if url is None or not url.startswith(("http://", "https://")):
                continue
            if url in self._cache:
                copy["verified"] = self._cache[url]
            elif url not in to_probe and len(to_probe) < self.max_checks:
                to_probe[url] = None
            elif url not in to_probe:
                copy["verified"] = None  # over this speech's budget: not checked

        # Pass 2: probe the batch concurrently, cache the outcomes. The
        # shared Session is safe here: urllib3's pool is thread-safe and
        # the probes are stateless HEAD/GETs.
        failed: set[str] = set()
        if to_probe:
            urls = list(to_probe)
            self.requests_sent += len(urls)
            workers = min(len(urls), DEFAULT_MAX_WORKERS)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                outcomes = list(pool.map(self._probe, urls))
            for url, outcome in zip(urls, outcomes):
                if outcome is None:  # a network error is no answer; a later speech may retry
                    failed.add(url)
                else:
                    self._cache[url] = outcome

        # Pass 3: everything now cached (or deliberately left out) maps back.
        for copy in checked:
            if copy.get("format_valid") is False:
                copy["verified"] = False
                continue
            url = check_url_for_resource(copy)
            if url is not None and url in self._cache:
                copy["verified"] = self._cache[url]
            elif url in failed:
                copy["verified"] = None
        return checked
