#!/usr/bin/env python3
"""Build a static, side-effect-safe inventory of every shipped example."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "examples"
LOCAL_FIXTURE_SMOKES = {
    "demo_ghost_mode.py": [
        "tests/test_linked_examples_classification.py::test_offline_linked_example_smokes_execute_without_external_io"
    ],
    "demo_mention_detection.py": [
        "tests/test_linked_examples_classification.py::test_offline_linked_example_smokes_execute_without_external_io"
    ],
    "demo_prompt_style.py": [
        "tests/test_linked_examples_classification.py::test_offline_linked_example_smokes_execute_without_external_io"
    ],
    "demo_hitl_integration.py": [
        "tests/test_linked_examples_classification.py::test_local_feishu_demo_harnesses_execute_without_external_io"
    ],
    "demo_feishu_mention_parsing.py": [
        "tests/test_linked_examples_classification.py::test_local_feishu_demo_harnesses_execute_without_external_io"
    ],
    "demo_mention_interrupt.py": [
        "tests/test_linked_examples_classification.py::test_local_feishu_demo_harnesses_execute_without_external_io"
    ],
    "quick_start.py": [
        "tests/test_quick_start_example_smoke.py::test_confirmed_quick_start_runs_without_llm_api_keys"
    ],
    "run_provider_debate.py": [
        "tests/test_run_provider_debate_smoke.py::test_run_provider_debate_completes_with_local_provider",
        "tests/test_run_provider_debate_smoke.py::test_run_provider_debate_warns_once_and_completes_without_memory_package",
    ],
    "demo_kimi_k3_debate.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_persona.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_structured_output.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "run_provider_agents.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "check_feishu_api.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "check_feishu_setup.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "check_messages.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "feishu_simple_test.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "get_chat_id.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "quick_check.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_all_bots.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_moderator_feishu.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "simple_monitor.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "debug_feishu_debate.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_biotech_feishu.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_debate_simple.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_feishu_provider_agent.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_kimi_k3_feishu.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_longpoll.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_longpoll_hitl.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_mention_interrupt_live.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "demo_user_mention_interrupt.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "feishu_debate.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "feishu_debate_config.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "run_feishu_hitl_test.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "run_longpoll_debug.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "run_with_logs.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
    "verify_memory_integration.py": [
        "tests/test_linked_examples_classification.py::test_live_gated_examples_refuse_without_confirmation"
    ],
}


def is_main_guard(node: ast.If) -> bool:
    return (
        isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        and len(node.test.comparators) == 1
        and isinstance(node.test.comparators[0], ast.Constant)
        and node.test.comparators[0].value == "__main__"
    )


def env_names(tree: ast.AST) -> list[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Attribute)
            and node.value.attr == "environ"
            and isinstance(node.value.value, ast.Name)
            and node.value.value.id == "os"
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
            and re.fullmatch(r"[A-Z][A-Z0-9_]*", node.slice.value)
        ):
            found.add(node.slice.value)
            continue
        if not isinstance(node, ast.Call) or not node.args:
            continue
        if not isinstance(node.func, ast.Attribute) or node.func.attr not in {"getenv", "get"}:
            continue
        first = node.args[0]
        if (
            isinstance(first, ast.Constant)
            and isinstance(first.value, str)
            and re.fullmatch(r"[A-Z][A-Z0-9_]*", first.value)
        ):
            found.add(first.value)
    return sorted(found)


def top_level_effects(tree: ast.Module) -> list[str]:
    effects: list[str] = []
    safe = (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    for node in tree.body:
        if isinstance(node, safe):
            continue
        if isinstance(node, ast.If) and is_main_guard(node):
            continue
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            value = node.value
            if isinstance(value, (ast.Constant, ast.Dict, ast.List, ast.Tuple, ast.Set)):
                continue
        effects.append(f"line {node.lineno}: {type(node).__name__}")
    return effects


def external_cost_markers(source: str, environment_variables: list[str]) -> list[str]:
    """Return conservative hints for examples needing external/auth preflight."""
    lowered = source.lower()
    markers = {
        label
        for needle, label in (
            ("claude", "Claude CLI"),
            ("feishu", "Feishu API"),
            ("agents_memory", "agents_memory service"),
            ("requests", "HTTP requests"),
            ("httpx", "HTTPX networking"),
            ("webhook", "webhook service"),
            ("create_llm_client", "LLM API/cost"),
            ("create_provider", "provider CLI/API"),
            ("minimax", "MiniMax API"),
            ("openrouter", "OpenRouter API"),
            ("anthropic", "Anthropic API"),
            ("openai", "OpenAI API"),
            ("urllib.request", "urllib networking"),
            ("http.client", "HTTP client networking"),
        )
        if needle in lowered
    }
    if any(
        name.endswith(("_API_KEY", "_API_TOKEN", "_APP_SECRET")) for name in environment_variables
    ):
        markers.add("API credentials/authentication")
    return sorted(markers)


def build_inventory() -> dict[str, object]:
    readme = (EXAMPLES / "README.md").read_text(encoding="utf-8")
    linked = set(re.findall(r"\[([^]]+\.py)\]\(([^)]+\.py)\)", readme))
    linked_names = {target for _, target in linked}
    rows: list[dict[str, object]] = []
    paths = sorted(EXAMPLES.glob("*.py"))
    path_names = {path.name for path in paths}
    if missing_smoke_examples := LOCAL_FIXTURE_SMOKES.keys() - path_names:
        raise RuntimeError(
            f"fixture smoke examples missing from inventory: {sorted(missing_smoke_examples)}"
        )
    for example, references in LOCAL_FIXTURE_SMOKES.items():
        for reference in references:
            test_path, separator, test_name = reference.partition("::")
            test_file = ROOT / test_path
            if not separator or not test_file.is_file() or test_name not in test_file.read_text():
                raise RuntimeError(f"fixture smoke evidence is invalid: {reference}")

    for path in paths:
        source = path.read_text(encoding="utf-8")
        syntax = "PASS"
        error = None
        try:
            tree = ast.parse(source, filename=str(path))
            compile(source, str(path), "exec")
        except (SyntaxError, ValueError) as exc:
            syntax = "FAIL"
            error = f"{type(exc).__name__}: {exc}"
            tree = ast.Module(body=[], type_ignores=[])
        effects = top_level_effects(tree)
        environment_variables = env_names(tree)
        external = external_cost_markers(source, environment_variables)
        rows.append(
            {
                "file": path.name,
                "linked_from_examples_readme": path.name in linked_names,
                "syntax": syntax,
                "syntax_error": error,
                "main_guard": any(
                    isinstance(node, ast.If) and is_main_guard(node) for node in tree.body
                ),
                "top_level_effects": effects,
                "environment_variables": environment_variables,
                "external_or_cost_markers": external,
                "local_fixture_smoke_status": (
                    "COVERED" if path.name in LOCAL_FIXTURE_SMOKES else "NOT_RUN"
                ),
                "local_fixture_smoke_evidence": LOCAL_FIXTURE_SMOKES.get(path.name, []),
                "runtime_status": "NOT_RUN",
                "runtime_reason": "No real provider, tenant, or external runtime was exercised by static/local fixture checks.",
            }
        )

    return {
        "schema_version": 1,
        "example_count": len(rows),
        "examples": rows,
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    payload = build_inventory()
    (args.output_dir / "example-inventory.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    rows = payload["examples"]
    assert isinstance(rows, list)

    lines = [
        "# Example Inventory",
        "",
        "Static syntax and side-effect inventory. `syntax=PASS` is not runtime acceptance; every runtime remains NOT_RUN until its external effects, credentials, and cost are preflighted.",
        "External/cost markers are conservative source hints (provider names, API-credential reads, and network clients); an absent marker does not prove an example is safe or offline.",
        "Local fixture-smoke coverage is reported separately from live/external runtime. `runtime_status=NOT_RUN` does not erase fixture-backed smoke coverage.",
        "",
        "| Example | Linked | Syntax | Main guard | Top-level effects | External/cost markers | Local fixture smoke | Live/external runtime |",
        "|---|---|---|---|---:|---|---|---|",
    ]
    for row in rows:
        markers = ", ".join(f"`{item}`" for item in row["external_or_cost_markers"]) or "—"
        lines.append(
            f"| `{row['file']}` | {'yes' if row['linked_from_examples_readme'] else 'no'} | {row['syntax']} | "
            f"{'yes' if row['main_guard'] else 'no'} | {len(row['top_level_effects'])} | {markers} | "
            f"{row['local_fixture_smoke_status']} | NOT_RUN |"
        )
    lines.extend(
        [
            "",
            "Machine-readable details, including environment-variable and top-level-effect locations: [example-inventory.json](example-inventory.json).",
            "",
        ]
    )
    (args.output_dir / "example-inventory.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
