"""What the guides say about the gate and about the two env files (issue I-092, ruling F12).

This repository has no CI: the local gate, ``scripts/gate_local.sh``, is the gate, and the Python
floor is the package metadata's (``requires-python``). A guide names CI only to say there is none.
``.env`` is read by the Python examples alone, which load a repository one when there is one (the
template names one variable, ``DEBATE_DEBUG``); the service and the runner never read ``.env`` and
take their settings from the environment that ``scripts/secrets.sh`` exports from ``secrets.env``
(``docs/usage/secrets.md``). A guide that names ``.env`` says both.

The acceptance spec is held as the guides are on the gate (issue I-099): no test under
``tests/acceptance/`` reads a spec, so its release checklist is read here. It names CI only to
say there is none, the criterion a release is held to names the local gate's script, and the
section opens with a dated note of what the tree no longer has, the Streamlit GUI, the Feishu
webhook server and Feishu long-polling, which its lines still name (WN-2).
"""

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
#: The guides a reader takes the repository's gate and its files from.
GUIDES = (
    "README.md",
    "README_zh.md",
    "docs/installation.md",
    "docs/installation_zh.md",
    "docs/DEPLOYMENT.md",
    "ENVIRONMENT.md",
    "CONTRIBUTING.md",
    "CLAUDE.md",
    "AGENTS.md",
)
#: The word "CI", not the end of a longer word.
CI = re.compile(r"(?<![A-Za-z])CI(?![A-Za-z])")
#: The guides that say what ``.env`` is for.
ENV_GUIDES = ("docs/DEPLOYMENT.md", "ENVIRONMENT.md", "CONTRIBUTING.md", "CLAUDE.md", "AGENTS.md")
#: What no guide says again: a dotenv file to copy for the service, or one that holds integrations.
NOT_SAID = (
    "Use `.env` file for local development",
    "cp .env.example .env",
    "Only add the integrations you use",
    "copy it to `.env` for source-based runs",
    "Uncomment optional credentials",
)
#: What each of them says: who loads the dotenv file, its one variable, who never reads it.
SAID = (
    "The Python examples load a repository `.env` when there is one",
    "`DEBATE_DEBUG`",
    "the service and the runner never read `.env`",
    "`secrets.env`",
)
RULE_FILES = ("CLAUDE.md", "AGENTS.md")
#: The acceptance spec; its section 9 is the checklist a release is held to.
SPEC = "tests/acceptance/specs/feature-plan.md"
#: The local gate, the one gate the repository has (ruling F12).
GATE = "scripts/gate_local.sh"


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("guide", GUIDES)
def test_a_guide_names_ci_only_to_say_there_is_none(guide):
    for line in _read(guide).splitlines():
        if CI.search(line):
            assert "no CI" in line, line


def test_the_acceptance_spec_holds_a_release_to_the_local_gate():
    """I-099 (NEW-723): the spec's release criterion said "GitHub CI is green on the target
    commit" and its scope listed CI among what a release covers, where the repository has none.
    As the guides, CI is named only to say there is none; one criterion of the checklist names
    the local gate's script for the target commit, and the script is in the tree."""
    text = _read(SPEC)
    for line in text.splitlines():
        if CI.search(line):
            assert "no CI" in line, line
    (criterion,) = [line for line in text.splitlines() if line.startswith("- [ ]") and GATE in line]
    assert "on the target commit" in criterion, criterion
    assert (ROOT / GATE).is_file()


#: What the spec still names and the tree no longer has: the plan row that removed each, and its
#: commit (WN-2, the lane's review of wave N).
RETIRED = {
    "Streamlit": ("row 6.5", "d06dd2d"),  # the GUI
    "webhook": ("row 5.6", "2a6b2cb"),  # the Feishu webhook server
    "long-poll": ("row 5.6", "2a6b2cb"),  # the Feishu long-polling client
}


def test_the_acceptance_spec_says_at_its_release_checklist_what_was_retired():
    """WN-2: the spec names the Streamlit GUI, the Feishu webhook server and Feishu long-polling
    in about twenty lines, three of them in this checklist ("GUI source path", "every advertised
    Feishu mode", "no unprotected public Streamlit/control/webhook"), and plan rows 6.5 and 5.6
    deleted the three. A release held to section 9 asked for a GUI source path and a webhook that
    do not exist. One dated note opens the section before its first criterion and says of each
    that it is retired, by which plan row and in which commit, and each commit is in the tree's
    history; a criterion of the checklist that names one of the three names one the note does."""
    text = _read(SPEC)
    section = text.split("## 9. Final release hard gates\n", 1)[1].split("\n## ", 1)[0]
    note, _, rest = section.strip().partition("\n\n")
    assert note.startswith("> Dated "), note
    criteria = [line for line in rest.splitlines() if line.startswith("- [ ]")]
    assert criteria and note in section.split(criteria[0], 1)[0]  # the note comes first
    named = [name for name in RETIRED if any(name.lower() in line.lower() for line in criteria)]
    assert set(named) == {"Streamlit", "webhook"}, named  # the three criteria the review found
    for name, (row, commit) in RETIRED.items():
        assert name.lower() in note.lower() and row in note and commit in note, (name, note)
    assert "retired" in note
    for _name, (_row, commit) in RETIRED.items():
        assert (
            subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=ROOT).returncode
            == 0
        )


@pytest.mark.parametrize("guide", ("docs/installation.md", "docs/installation_zh.md"))
def test_the_floor_the_install_guides_name_is_the_package_metadata_s(guide):
    """The guides said the package metadata "and CI" target the floor: the metadata does, and the
    guide quotes it, so a changed floor fails here."""
    pyproject = tomllib.loads(_read("pyproject.toml"))
    floor = pyproject["project"]["requires-python"]
    assert f'`requires-python = "{floor}"`' in _read(guide), guide


@pytest.mark.parametrize("guide", ENV_GUIDES)
def test_a_guide_that_names_the_dotenv_file_says_what_reads_either_file(guide):
    text = _read(guide)
    for phrase in NOT_SAID:
        assert phrase not in text, phrase
    for said in SAID:
        assert said in text, f"{guide} does not say: {said}"


def test_the_two_agent_rule_files_say_it_on_the_same_line():
    """AGENTS.md mirrors CLAUDE.md: the no-secrets rule is one line, the same in both."""
    lines = {
        name: [line.strip() for line in _read(name).splitlines() if "never read `.env`" in line]
        for name in RULE_FILES
    }
    for name, found in lines.items():
        assert len(found) == 1, f"{name} says it {len(found)} times, not once"
    assert lines["CLAUDE.md"] == lines["AGENTS.md"]
