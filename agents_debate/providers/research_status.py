"""Normalize web-search evidence emitted by CLI provider trajectories."""

import re
from typing import Any, Dict, Iterable, List


def _walk(value: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _search_node(node: Dict[str, Any]) -> bool:
    labels = [node.get("type"), node.get("name"), node.get("tool_name")]
    return any(
        isinstance(label, str)
        and ("web_search" in label.casefold() or label.casefold() == "websearch")
        for label in labels
    )


def _source_records(value: Any) -> List[Dict[str, str]]:
    sources: List[Dict[str, str]] = []
    for node in _walk(value):
        url = node.get("url") or node.get("link")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            continue
        if any(source["url"] == url for source in sources):
            continue
        title = node.get("title") or node.get("name") or url
        sources.append({"title": str(title)[:300], "url": url[:2048]})
        if len(sources) >= 20:
            break
    if len(sources) < 20:
        serialized = str(value)
        for url in re.findall(r"https?://[^\s\"'<>]+", serialized):
            url = url.rstrip(".,;:!?)")
            if not any(source["url"] == url for source in sources):
                sources.append({"title": url, "url": url[:2048]})
            if len(sources) >= 20:
                break
    return sources


def normalize_search_activity(trajectory: List[Dict[str, Any]], enabled: bool) -> Dict[str, Any]:
    """Summarize observed search calls without inferring them from agent prose.

    Provider event formats differ and some expose only tool-call events, not
    their results. In those cases the status stays ``unknown``.
    """
    if not enabled:
        return {"enabled": False, "status": "disabled", "calls": 0, "sources": []}

    nodes = list(_walk(trajectory))
    search_nodes = [node for node in nodes if _search_node(node)]
    calls = [
        node
        for node in search_nodes
        if (
            node.get("type") in {"tool_use", "web_search_call", "web_search"}
            or (isinstance(node.get("type"), str) and node["type"].startswith("web_search_call."))
        )
        or node.get("name")
        or node.get("tool_name")
    ]
    # Codex records a web_search_call item with lifecycle events; count one
    # call per item id instead of counting both started and completed events.
    call_ids = {
        str(node.get("id"))
        for node in calls
        if node.get("id") is not None
    }
    call_count = len(call_ids) if call_ids else len(calls)

    result_nodes = [
        node
        for node in nodes
        if node.get("type") == "tool_result"
        and (
            str(node.get("tool_use_id")) in call_ids
            or (isinstance(node.get("tool_name"), str) and _search_node(node))
        )
    ]
    completed_search_nodes = [
        node
        for node in search_nodes
        if node.get("status") in {"completed", "failed", "error"}
        or node.get("type") in {"web_search_call.completed", "web_search_call.failed"}
        or node.get("results") is not None
        or node.get("result") is not None
    ]
    observed_results = result_nodes + completed_search_nodes
    sources: List[Dict[str, str]] = []
    for node in observed_results:
        for source in _source_records(node):
            if not any(existing["url"] == source["url"] for existing in sources):
                sources.append(source)
            if len(sources) >= 20:
                break

    failed = any(
        node.get("is_error") is True
        or bool(node.get("error"))
        or node.get("status") in {"failed", "error"}
        or node.get("type") == "web_search_call.failed"
        for node in observed_results
    )
    if not calls:
        status = "unknown"
    elif failed:
        status = "failed"
    elif sources:
        status = "sources_returned"
    elif observed_results:
        status = "called_no_sources"
    else:
        status = "unknown"

    return {
        "enabled": True,
        "status": status,
        "calls": call_count,
        "sources": sources,
    }
