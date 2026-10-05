"""Debate Result Export Utilities

Provides functions to export debate results to various formats (JSON, etc.)
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from agents_debate.core.state import DebateState

OUTPUTS_DIR_ENV = "AGENTS_DEBATE_OUTPUTS_DIR"


def get_outputs_dir() -> Path:
    """Resolve the exports directory.

    AGENTS_DEBATE_OUTPUTS_DIR wins when set. The default is anchored at the
    repository root derived from this file — never the process cwd: the GUI
    is launched from arbitrary working directories and used to scatter a new
    outputs/ into each of them.
    """
    override = os.environ.get(OUTPUTS_DIR_ENV)
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "outputs"


def _format_resources_for_export(resources: list) -> list:
    """Format resources for JSON export

    Args:
        resources: List of Resource objects

    Returns:
        List of formatted resource dicts
    """
    formatted = []
    for r in resources:
        formatted.append(
            {
                "type": r.get("type"),
                "title": r.get("title"),
                "authors": r.get("authors"),
                "year": r.get("year"),
                "journal": r.get("journal"),
                "url": r.get("url"),
                "doi": r.get("doi"),
                "relevance": r.get("relevance"),
                "verified": r.get("verified", False),
                "format_valid": r.get("format_valid", False),
                "confidence": r.get("confidence"),
            }
        )
    return formatted


def _collect_all_resources(state: DebateState) -> dict:
    """Collect all unique resources from debate messages

    Args:
        state: Debate state

    Returns:
        Dict with resources categorized by type
    """
    from collections import defaultdict

    # Track unique resources by URL/DOI
    seen_resources = {}
    resources_by_type = defaultdict(list)
    resource_agents = defaultdict(set)  # Track which agents cited each resource

    for msg in state["messages"]:
        agent_name = msg.get("agent_name", "Unknown")
        for resource in msg.get("resources", []):
            # Create a unique key for the resource
            key = resource.get("doi") or resource.get("url") or resource.get("title", "")

            if key and key not in seen_resources:
                seen_resources[key] = resource
                resources_by_type[resource.get("type", "other")].append(resource)

            # Track which agents cited this resource
            if key:
                resource_agents[key].add(agent_name)

    # Format output with agent attribution
    output = {"total_count": len(seen_resources), "by_type": {}, "all_resources": []}

    for resource_type, resources in resources_by_type.items():
        type_resources = []
        for r in resources:
            key = r.get("doi") or r.get("url") or r.get("title", "")
            r_copy = dict(r)
            r_copy["cited_by"] = list(resource_agents.get(key, set()))
            type_resources.append(r_copy)

        output["by_type"][resource_type] = type_resources
        output["all_resources"].extend(type_resources)

    return output


class DebateExporter:
    """Debate result exporter"""

    @staticmethod
    def export_to_json(
        state: DebateState,
        output_path: Optional[str] = None,
        pretty: bool = True,
        aborted: bool = False,
    ) -> str:
        """Export debate record to JSON

        Args:
            state: Debate state
            output_path: Output file path (default: anchored outputs/debate_{timestamp}.json)
            pretty: Whether to format JSON (default True)
            aborted: Mark the export as a crash-path partial (status metadata
                + ``_aborted`` filename suffix) so it cannot be mistaken for
                a completed debate's archive

        Returns:
            Exported file path
        """
        # Determine output path
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            suffix = "_aborted" if aborted else ""
            output_path = str(get_outputs_dir() / f"debate_{timestamp}{suffix}.json")

        # Ensure output directory exists
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # Build export data
        export_data = {
            "metadata": {
                "topic": state["topic"],
                "description": state.get("description"),
                "start_time": state.get("start_time"),
                "end_time": datetime.utcnow().isoformat(),
                "total_rounds": state["current_round"],
                "total_messages": len(state["messages"]),
                "final_stage": state["current_stage"].value,
                "shuffle_enabled": state["config"].get("shuffle_speakers", False),
                "status": "aborted" if aborted else "completed",
            },
            "agents": [],
            "messages": [],
            "resources": _collect_all_resources(state),  # All unique resources
            "conclusion": None,
            "termination": {},
        }

        # Agent information
        for name, info in state["agents"].items():
            export_data["agents"].append(
                {
                    "name": name,
                    "stance": (
                        info["stance"].value if hasattr(info["stance"], "value") else info["stance"]
                    ),
                    "role": info["role"],
                    "speak_count": info["speaks_count"],
                    "is_active": info["is_active"],
                    "last_speak_time": info.get("last_speak_time"),
                }
            )

        # Message history
        for msg in state["messages"]:
            message_dict = {
                "id": msg["id"],
                "agent": msg["agent_name"],
                "stance": msg.get("agent_stance"),
                "role": msg["role"].value if hasattr(msg["role"], "value") else str(msg["role"]),
                "content": msg["content"],
                "timestamp": msg["timestamp"],
                "round": msg.get("round_number"),
                "stage": (
                    msg["stage"].value if hasattr(msg["stage"], "value") else str(msg["stage"])
                ),
                "metadata": msg.get("metadata", {}),
                "resources": _format_resources_for_export(msg.get("resources", [])),
            }
            export_data["messages"].append(message_dict)

        # Conclusion (extracted from Judge message)
        for msg in reversed(state["messages"]):
            if msg.get("agent_name") == "Judge":
                export_data["conclusion"] = {
                    "content": msg["content"],
                    "timestamp": msg["timestamp"],
                }
                break

        # Termination status
        termination = state.get("termination_status", {})
        export_data["termination"] = {
            "should_terminate": termination.get("should_terminate", True),
            "reason": termination.get("reason", ""),
            "consensus_level": termination.get("consensus_level", 0.0),
            "convergence_score": termination.get("convergence_score", 0.0),
        }

        # Write to file
        with open(output_path, "w", encoding="utf-8") as f:
            if pretty:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
            else:
                json.dump(export_data, f, ensure_ascii=False)

        return output_path

    @staticmethod
    def export_summary(state: DebateState) -> Dict[str, Any]:
        """Export debate summary (without complete message content)

        Args:
            state: Debate state

        Returns:
            Summary dictionary
        """
        return {
            "topic": state["topic"],
            "rounds": state["current_round"],
            "total_messages": len(state["messages"]),
            "agents": [
                {
                    "name": name,
                    "stance": (
                        info["stance"].value if hasattr(info["stance"], "value") else info["stance"]
                    ),
                    "speak_count": info["speaks_count"],
                }
                for name, info in state["agents"].items()
            ],
            "termination_reason": state.get("termination_status", {}).get("reason", ""),
            "consensus_level": state.get("termination_status", {}).get("consensus_level", 0.0),
        }

    @staticmethod
    def export_messages_only(
        state: DebateState, output_path: Optional[str] = None, include_metadata: bool = True
    ) -> str:
        """Export message content only (for text analysis, etc.)

        Args:
            state: Debate state
            output_path: Output file path
            include_metadata: Whether to include metadata (round, stage, etc.)

        Returns:
            Exported file path
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = str(get_outputs_dir() / f"messages_{timestamp}.json")

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        messages = []
        for msg in state["messages"]:
            message_data = {
                "agent": msg["agent_name"],
                "content": msg["content"],
                "timestamp": msg["timestamp"],
            }

            if include_metadata:
                message_data.update(
                    {
                        "round": msg.get("round_number"),
                        "stage": (
                            msg["stage"].value
                            if hasattr(msg["stage"], "value")
                            else str(msg["stage"])
                        ),
                        "stance": msg.get("agent_stance"),
                    }
                )

            messages.append(message_data)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(messages, f, ensure_ascii=False, indent=2)

        return output_path
