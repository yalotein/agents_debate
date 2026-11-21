"""Trusted reverse-proxy identity helpers for GUI-scoped data."""

from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Mapping
from typing import Optional

_HEADER_NAME = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]{1,128}$")


def memory_user_id_from_headers(
    headers: Mapping[str, str], *, header_name: str, secret: str
) -> Optional[str]:
    """Return a stable, non-PII memory key from a trusted proxy subject.

    The reverse proxy must authenticate the user, remove any client-supplied
    instance of this header, and set its own immutable opaque subject value.
    HMAC prevents raw identities and simple dictionary matches from entering
    the memory database. The secret must remain stable to preserve recall.
    Missing or ambiguous identity fails closed.
    """
    if not isinstance(header_name, str) or not _HEADER_NAME.fullmatch(header_name):
        return None
    if not isinstance(secret, str) or len(secret) < 32:
        return None
    if not isinstance(headers, Mapping):
        return None

    identity = None
    wanted = header_name.casefold()
    for key, value in headers.items():
        if isinstance(key, str) and key.casefold() == wanted:
            if identity is not None:
                return None
            identity = value

    if not isinstance(identity, str):
        return None
    identity = identity.strip()
    if (
        not identity
        or len(identity) > 512
        or "," in identity
        or any(ord(char) < 32 or ord(char) == 127 for char in identity)
    ):
        return None

    digest = hmac.new(secret.encode("utf-8"), identity.encode("utf-8"), hashlib.sha256)
    return "web_" + digest.hexdigest()


def bind_authenticated_memory_scope(
    config,
    headers,
    *,
    trusted_header: str,
    identity_secret: str,
    memory_dsn_configured: bool,
) -> bool:
    """Bind GUI memory to the authenticated proxy subject, or fail closed.

    With neither the trusted header nor the identity secret configured, the GUI
    is single-user and keeps the configured tenant and user.
    """
    memory_config = getattr(config, "memory", None)
    if memory_config is None:
        return True
    memory_requested = memory_config.enabled is True or (
        memory_config.enabled is None and memory_dsn_configured
    )
    if memory_config.enabled is True and not (memory_config.dsn or memory_dsn_configured):
        memory_requested = False
    if not memory_requested:
        return True

    # agents_memory's public semantic search is tenant-only. Use the
    # user-scoped DB fallback until upstream search supports user filtering.
    memory_config.semantic_index_enabled = False
    if not (trusted_header.strip() or identity_secret.strip()):
        # No login proxy configured: one local user keeps the configured scope.
        return True

    memory_user = memory_user_id_from_headers(
        headers, header_name=trusted_header, secret=identity_secret
    )
    if not memory_user:
        return False

    # agents_memory accepts a personal scope only when tenant equals user.
    memory_config.tenant = memory_config.user = memory_user
    return True
