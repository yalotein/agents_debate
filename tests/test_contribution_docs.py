"""CONTRIBUTING.md's "Before you push" says how a change reaches the tree (issue I-027), and the two
agent rule files point at it with one line each.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SECTION = "## Before you push"
POINTER = "CONTRIBUTING.md#before-you-push"
RULE_FILES = ("CLAUDE.md", "AGENTS.md")

#: What the section says, each fragment from what the repository shows: the hook's own header
#: (``scripts/hooks/pre-push``), the gate's header (no CI; this script is the gate) and the State
#: block of ``docs/HANDOFF.md`` (a branch pushed, a pull request against the branch the owner
#: names, open for the owner's review and merge).
MODEL = (
    "feature branch",  # where a change is committed
    "no CI",  # the gate's header
    "scripts/gate_local.sh",  # the gate
    "scripts/hooks/pre-push",  # the hook that runs it before a push
    "git config core.hooksPath scripts/hooks",  # how the hook is installed
    "pull request",  # how a branch lands
    "`main`",  # the branch the owner names by default
    "does not merge",  # what the author of a branch does not do
)


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_before_you_push_names_the_branch_and_pull_request_model():
    """I-027: the section said how the gate runs and not how a branch reaches the tree."""
    contributing = _read("CONTRIBUTING.md")
    assert SECTION in contributing, "CONTRIBUTING.md has no 'Before you push' section"
    section = contributing.split(SECTION, 1)[1].split("\n## ", 1)[0]
    missing = [said for said in MODEL if said not in section]
    if missing:
        pytest.fail("'Before you push' does not name the model, missing: " + "; ".join(missing))


def test_each_rule_file_carries_the_same_line_to_it():
    """I-027: neither CLAUDE.md nor AGENTS.md named the model. Each carries one line that says it
    and points at the section, and the two lines are the same: AGENTS.md mirrors CLAUDE.md."""
    lines = {
        name: [line.strip() for line in _read(name).splitlines() if POINTER in line]
        for name in RULE_FILES
    }
    for name, found in lines.items():
        assert len(found) == 1, f"{name} names the section {len(found)} times, not once"
    assert lines["CLAUDE.md"] == lines["AGENTS.md"]
    for said in ("feature branch", "pull request", "does not merge"):
        assert said in lines["CLAUDE.md"][0], said
