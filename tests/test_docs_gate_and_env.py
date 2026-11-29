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
webhook server and Feishu long-polling, which its lines still name (WN-2). Its other lines that
named what a plan row deleted are dated the same way and say what the tree has: the legacy CLI's
modes and flags and the flow-control LLM (I-109), and its Codex case offers the seat where the
README does.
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


#: What the spec named and a plan row deleted (I-109, NEW-750): what each word named, the plan row
#: that deleted it and the row's commit. "unsupported stub" named Codex, which no row deleted: the
#: tree offers it on a condition, so that line is corrected, not retired.
DELETED = {
    "the legacy CLI": ("plan row 5.6", "2a6b2cb"),  # the wizard, quick and demo modes, their flags
    "the flow-control LLM": ("plan row 3.2", "ab4d1ad"),
}
GONE = {
    "unsupported stub": None,
    "interactive command loop": "the legacy CLI",
    "interactive-mode": "the legacy CLI",
    "quick mode": "the legacy CLI",
    "demo mode": "the legacy CLI",
    "--agents": "the legacy CLI",
    "--human": "the legacy CLI",
    "flow LLM": "the flow-control LLM",
    "flow control": "the flow-control LLM",
}
DATED = "Dated 2026-11-29 (wave O row O.2; I-109)"
#: The cases that asked for the legacy CLI's modes and command loop: retired with them.
RETIRED_CASES = ("H13", "A01", "A02", "A03")


def _case(text: str, case: str) -> str:
    """The spec's one line of a case family that starts with the case's id."""
    (line,) = [line for line in text.splitlines() if line.startswith(f"- {case} ")]
    return line


def _in_history(commit: str) -> bool:
    return (
        subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=ROOT).returncode == 0
    )


def test_a_line_of_the_acceptance_spec_that_names_what_a_plan_row_deleted_is_dated():
    """I-109 (NEW-750): eight lines said what the tree does not, none dated. H13, A01, A02, A03
    and A04 named the legacy CLI's command loop, its wizard, quick and demo modes and its
    ``--agents`` and ``--human`` flags, which plan row 5.6 deleted; A16 and a criterion of the
    release checklist named the flow-control LLM, which plan row 3.2 deleted; P14 called Codex "an
    explicit unsupported stub", which the tree offers on a condition. A line that uses one of the
    words is dated and, where something was deleted, names the plan row and its commit, which is
    in the tree's history. A case that asked for what was deleted says it is retired; a corrected
    line keeps the word for its dated clause alone, so nothing is asked of a release in the word."""
    lines = _read(SPEC).splitlines()
    named = [line for line in lines if any(word in line for word in GONE)]
    undated = [line for line in named if DATED not in line]
    assert not undated, undated
    for line in named:
        before, dated, _ = line.partition(DATED)
        assert dated, line
        words = [word for word in GONE if word in line]
        retired = " retired: " in before and "was deleted" in before
        assert retired or not any(word in before for word in words), line
        for thing in {GONE[word] for word in words} - {None}:
            row, commit = DELETED[thing]
            assert row in line and commit in line, (thing, line)
            assert _in_history(commit), commit
    for case in RETIRED_CASES:
        assert f"- {case} retired:" in _case(_read(SPEC), case), case


def test_the_acceptance_spec_offers_codex_where_the_readme_does():
    """I-109: P14 said Codex "remains an explicit unsupported stub and is not advertised as
    working". The Codex provider is written (wave L row L.5) and offered only where
    ``AD_ENABLE_CODEX=1`` is set and its read canary prints REFUSED on the host (rulings F35 and
    F99), which the README says. P14 asks that, and the provider reads the flag."""
    before, _, _ = _case(_read(SPEC), "P14").partition(DATED)
    readme = [
        line
        for line in _read("README.md").splitlines()
        if "AD_ENABLE_CODEX=1" in line and "REFUSED" in line
    ]
    assert readme, "the README no longer offers Codex on the flag and the canary"
    assert "AD_ENABLE_CODEX=1" in before and "REFUSED" in before, before
    assert "AD_ENABLE_CODEX" in _read("agents_debate/providers/codex_provider.py")


def test_what_the_acceptance_spec_names_in_place_of_the_legacy_cli_is_in_the_tree():
    """The corrected lines say what the tree has: a real debate from the CLI is ``agents-debate
    run``, which takes ``--rounds`` and ``--seat`` (A01, A04), the CLI steers a debate with
    ``debates pause``, ``resume``, ``stop`` and ``say`` (H13), and ``quick_debate()`` and
    ``examples/quick_start.py`` stay (A02). Each name is read from the tree, so a line that
    outlives what it names fails here."""
    from agents_debate.engine import quick_debate  # noqa: F401
    from agents_debate.faces.cli import build_parser

    def help_of(*words: str) -> str:
        parser = build_parser("en")
        for word in words:
            # argparse has no public reader of its subparsers; the one it keeps is typed loosely.
            parser = parser._subparsers._group_actions[0].choices[word]  # type: ignore[union-attr, index]
        return "".join(parser.format_help().split())

    assert callable(quick_debate) and (ROOT / "examples/quick_start.py").is_file()
    text = _read(SPEC)
    said = {case: _case(text, case) for case in ("H13", "A01", "A02", "A04")}
    assert "`agents-debate run`" in said["A01"], said["A01"]
    run = help_of("run")
    assert "--rounds" in run and "--seat" in run
    assert "`--rounds`" in said["A04"] and "`--seat`" in said["A04"], said["A04"]
    debates = help_of("debates")
    for word in ("pause", "resume", "stop", "say"):
        assert word in debates, word
    for name in ("`agents-debate debates pause`", "`resume`", "`stop`", "`say`"):
        assert name in said["H13"], name
    assert "`quick_debate()`" in said["A02"] and "`examples/quick_start.py`" in said["A02"]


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
