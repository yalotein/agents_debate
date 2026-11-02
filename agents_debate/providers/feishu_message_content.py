"""Parsing helpers for Feishu rich-text (post) message payloads."""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Tuple


def parse_post_content(
    raw_content: Any, mention_records: Iterable[Dict[str, Any]] = ()
) -> Tuple[str, List[Dict[str, Any]]]:
    """Flatten a Feishu ``post`` body and extract @ elements in display order.

    Feishu post bodies contain paragraphs (lists of tagged elements). Some
    localized post bodies wrap those paragraphs in ``zh_cn``/``en_us``.
    ``mention_records`` is the message-level metadata supplied by the event or
    history API; it provides display names for ``at`` elements that carry only
    a user ID in the content tree.
    """
    if isinstance(raw_content, str):
        try:
            data = json.loads(raw_content)
        except json.JSONDecodeError:
            return raw_content, []
    else:
        data = raw_content
    if not isinstance(data, dict):
        return "", []

    for locale in ("zh_cn", "en_us"):
        localized = data.get(locale)
        if isinstance(localized, dict) and isinstance(localized.get("content"), list):
            data = localized
            break

    paragraphs = data.get("content", [])
    if not isinstance(paragraphs, list):
        return "", []

    names_by_id: Dict[str, str] = {}
    for mention in mention_records:
        if not isinstance(mention, dict):
            continue
        user_id = mention.get("id") or mention.get("user_id")
        name = mention.get("name") or mention.get("user_name")
        if user_id and name:
            names_by_id[str(user_id)] = str(name)

    text_parts: List[str] = []
    parsed_mentions: List[Dict[str, Any]] = []
    for paragraph_index, paragraph in enumerate(paragraphs):
        if not isinstance(paragraph, list):
            continue
        for element in paragraph:
            if not isinstance(element, dict):
                continue
            tag = element.get("tag")
            if tag in {"text", "a", "md"}:
                text_parts.append(str(element.get("text", "")))
            elif tag == "at":
                user_id = element.get("user_id") or element.get("id")
                name = (
                    element.get("user_name")
                    or element.get("name")
                    or names_by_id.get(str(user_id), "")
                )
                if name:
                    name = str(name).removeprefix("@")
                    text_parts.append(f"@{name}")
                    parsed_mentions.append({"type": "user", "user_id": user_id, "user_name": name})
        if paragraph_index < len(paragraphs) - 1:
            text_parts.append("\n")

    return "".join(text_parts), parsed_mentions
