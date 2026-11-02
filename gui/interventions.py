"""Side-effect boundary for GUI-originated human interventions."""

from datetime import datetime, timezone
from typing import Any, Optional


def submit_gui_intervention(
    gateway: Any,
    orchestrator: Any,
    content: str,
    target_agent: Optional[str],
    current_round: int,
) -> tuple[str, Optional[dict[str, Any]]]:
    """Accept an intervention before stopping providers or creating transcript data.

    Returns ``("empty", None)`` for blank input, ``("rejected", None)`` when
    the gateway refuses it, or ``("accepted", message)`` after registration.
    This keeps the user-visible transcript and provider stop callbacks aligned
    with the gateway's authoritative acceptance result.
    """
    if not isinstance(content, str) or not content.strip():
        return "empty", None
    if not gateway.request_human_intervention(
        message=content,
        source="gui_user",
        target_agent=target_agent,
    ):
        return "rejected", None

    if orchestrator and getattr(orchestrator, "agents", None):
        for agent in orchestrator.agents.values():
            provider = getattr(agent, "provider", None)
            if provider is not None and hasattr(provider, "stop"):
                provider.stop()

    timestamp = datetime.now(timezone.utc).isoformat()
    return "accepted", {
        "id": f"gui-interrupt-{timestamp}",
        "timestamp": timestamp,
        "role": "human_interrupt",
        "agent_name": "Human",
        "agent_stance": None,
        "content": content,
        "stage": None,
        "round_number": current_round,
        "metadata": {"target": target_agent or "all"},
        "resources": [],
    }
