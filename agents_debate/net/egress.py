"""The one egress guard for connections to addresses nobody vetted (design 11 section 9.2, design
12 TB7): the A2A client and the citation link checker both resolve and connect through it.

:func:`resolve` looks the host up once. Every answer must be a global unicast address:
loopback, private, link-local, CGNAT, NAT64 (``64:ff9b::/96`` and the local-use
``64:ff9b:1::/48``), multicast, reserved and site-local addresses are refused, and so is a port
other than the scheme's own (443, or 80 where plain HTTP is allowed). :func:`connect` opens the
socket to that resolved address (no second lookup), with TLS checked against the URL's host.
The guard makes one exchange possible and never follows a redirect; a caller that wants the
next hop sends it through :func:`resolve` again. A socket timeout bounds each ``recv`` only, so
a peer that sends one byte just inside it holds a read open for ever: a :class:`Deadline`
handed to :func:`connect` shuts the socket down at one wall-clock instant instead, TLS
handshake included.

``allow_loopback`` admits a loopback answer (any port, plain HTTP too) for a test server on
the same machine; it never admits a private or any other range. It is off by default, a keyword
set only by code from the operator's own environment (``AD_A2A_ALLOW_LOOPBACK=1``, ruling F46)
or by a test; no debate or seat config reaches it (``providers.DEBATE_CONFIG_KEYS``).
"""

from __future__ import annotations

import ipaddress
import socket
import ssl
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

PORTS = {"https": 443, "http": 80}
_NAT64 = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))


class Refused(ValueError):
    """The guard refused a URL before any connection: ``reason`` says why."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Destination:
    """A URL that passed the guard and the one address its socket goes to."""

    scheme: str
    host: str
    port: int
    address: str


def _public(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    # is_global alone passes multicast, NAT64, IPv4-compatible and site-local IPv6.
    return not (
        not address.is_global
        or address.is_multicast
        or address.is_reserved
        or getattr(address, "is_site_local", False)
        or any(address in net for net in _NAT64)
    )


def resolve(
    url: str, *, schemes: tuple[str, ...] = ("https",), allow_loopback: bool = False
) -> Destination:
    """The URL's destination, its host resolved once. Raises :class:`Refused` with
    ``https_required``, ``port_not_allowed``, ``address_not_allowed`` or ``bad_url``."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise Refused("bad_url") from None
    if parts.scheme not in PORTS or not parts.hostname or parts.username is not None:
        raise Refused("bad_url")
    host = parts.hostname.rstrip(".")
    port = port or PORTS[parts.scheme]
    shape = None
    if parts.scheme not in schemes:
        shape = "https_required"
    elif port != PORTS[parts.scheme]:
        shape = "port_not_allowed"
    if shape and not allow_loopback:
        raise Refused(shape)
    try:
        found = [ipaddress.ip_address(host.split("%", 1)[0])]
    except ValueError:
        try:
            answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            found = [ipaddress.ip_address(str(a[4][0]).split("%", 1)[0]) for a in answers]
        except (OSError, UnicodeError, ValueError):
            raise Refused("address_not_allowed") from None
    if not found:
        raise Refused("address_not_allowed")
    if not (allow_loopback and all(a.is_loopback for a in found)):
        if shape:
            raise Refused(shape)
        if not all(_public(a) for a in found):
            raise Refused("address_not_allowed")
    return Destination(parts.scheme, host, port, str(found[0]))


def resolve_within(
    seconds: float, url: str, *, schemes: tuple[str, ...] = ("https",), allow_loopback: bool = False
) -> Destination:
    """:func:`resolve` within ``seconds`` of wall-clock time: ``getaddrinfo`` itself has no
    timeout. Raises :class:`TimeoutError` past it (the lookup is left to end on its own)."""
    found: list[Destination | Refused] = []

    def look() -> None:
        try:
            found.append(resolve(url, schemes=schemes, allow_loopback=allow_loopback))
        except Refused as refused:
            found.append(refused)

    worker = threading.Thread(target=look, daemon=True)
    worker.start()
    worker.join(seconds)
    if not found:
        raise TimeoutError("lookup")
    if isinstance(found[0], Refused):
        raise found[0]
    return found[0]


class Deadline:
    """Shuts a socket down at ``until`` (``time.monotonic()``): every read and write on it then
    ends, however slowly the peer feeds it. :meth:`cancel` when the exchange is over."""

    def __init__(self, until: float) -> None:
        self.until = until
        self._timer: threading.Timer | None = None

    def watch(self, sock: socket.socket) -> None:
        self._timer = threading.Timer(max(0.0, self.until - time.monotonic()), _shut, (sock,))
        self._timer.daemon = True
        self._timer.start()

    def cancel(self) -> None:
        if self._timer is not None:
            self._timer.cancel()


def _shut(sock: socket.socket) -> None:
    try:  # the plain socket's method: it ends the fd under any TLS layer, from any thread
        socket.socket.shutdown(sock, socket.SHUT_RDWR)
    except OSError:
        pass  # already closed


def connect(
    dest: Destination,
    connect_seconds: float,
    read_seconds: float,
    deadline: Deadline | None = None,
) -> socket.socket:
    """A socket to the pinned address; TLS names the URL's host, so the certificate must too.
    With a ``deadline`` the TLS handshake runs after it watches the socket."""
    sock = socket.create_connection((dest.address, dest.port), timeout=connect_seconds)
    try:
        if dest.scheme == "https" and deadline is None:
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=dest.host)
        elif dest.scheme == "https":
            sock = ssl.create_default_context().wrap_socket(
                sock, server_hostname=dest.host, do_handshake_on_connect=False
            )
        if deadline is not None:
            deadline.watch(sock)
        if isinstance(sock, ssl.SSLSocket) and deadline is not None:
            sock.do_handshake()
        sock.settimeout(read_seconds)
    except BaseException:
        sock.close()
        raise
    return sock
