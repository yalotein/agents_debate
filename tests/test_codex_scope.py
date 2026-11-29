"""The Codex CLI provider is registered beside Claude Code CLI, and offered only where its read
canary prints REFUSED.

Ruling F35 (D6, E13): no Codex debater runs until a Codex read canary prints REFUSED on the
host, whatever ``AD_ENABLE_CODEX`` says. Since wave L row L.5 (I-082) that canary exists and the
runner, the service and the in-process provider read its verdict, with the switch (rulings F98
and F99); since wave M row M.4 (I-093) ``seat --provider codex`` reads it too, in its own
process, refused without the switch and while the canary prints other than REFUSED
(``tests/test_seat_codex.py``). Every guide that names the switch says both, and
none says again that the switch alone lets a debater run, that one face still offers Codex, or
that no canary exists.
"""

import re
from pathlib import Path

import pytest

from agents_debate.providers import create_provider
from agents_debate.providers.codex_provider import CodexProvider

ROOT = Path(__file__).resolve().parents[1]


def test_codex_provider_is_registered_and_uses_cli_read_only():
    provider = CodexProvider()

    assert isinstance(create_provider("codex"), CodexProvider)
    assert provider.sandbox == "read-only"
    with pytest.raises(ValueError, match="read-only"):
        CodexProvider(sandbox="danger-full-access")


def test_provider_docstrings_describe_codex_cli_support():
    sources = (
        "agents_debate/agents/__init__.py",
        "agents_debate/agents/provider_agent.py",
        "agents_debate/providers/base.py",
    )
    combined = "\n".join((ROOT / path).read_text(encoding="utf-8") for path in sources)

    assert 'provider_type="claude_code" or "codex"' not in combined
    assert "Codex CLI" in combined


def test_active_user_docs_describe_both_cli_backends():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_zh = (ROOT / "README_zh.md").read_text(encoding="utf-8")
    architecture = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
    pitfalls = (ROOT / "docs/learning/common_pitfalls.md").read_text(encoding="utf-8")

    assert "Codex CLI" in readme
    assert "Codex CLI" in readme_zh
    assert "Codex CLI" in architecture
    assert "Codex CLI" in pitfalls


def test_provider_example_offers_both_cli_backends():
    example = (ROOT / "examples/run_provider_debate.py").read_text(encoding="utf-8")

    assert "Can easily switch to Codex Provider (to be implemented)" not in example
    assert 'choices=["claude_code", "codex"]' in example
    assert "no Codex read canary yet" not in example  # the canary exists since wave L row L.5


#: How a line of a guide names ``agents-debate seat --provider codex``, in either language: the two
#: words as the command is typed (``--provider codex``, the usage line's ``--provider
#: claude_code|codex``), or within a few words of each other, as the Chinese guides write it (以
#: `codex` 作为 `--provider`, 把 `--provider` 换成 `codex`; I-103, NEW-730).
COMMAND = re.compile(r"--provider[^\n]{0,24}?codex|codex[^\n]{0,24}?--provider", re.IGNORECASE)
#: What such a line says, in the words of either language: the verdict the command runs under (the
#: canary's own word, which a Chinese guide prints as it is), or that the command is refused.
VERDICT = ("REFUSED", "refused", "拒绝")


def offered_without_the_verdict(line: str) -> bool:
    """A line of a guide that names ``agents-debate seat --provider codex`` and says neither the
    verdict the command runs under nor that it is refused. A read of words: it cannot see a
    sentence that waives the verdict in other words, and the refusal a line names may be another's.
    """
    return bool(COMMAND.search(line)) and not any(word in line for word in VERDICT)


def test_no_guide_documents_a_codex_command_to_run():
    """Review F12 asked every documented `--provider codex` command to name the switch, which
    then let the provider run (R2 lenses:ADSEC-2). Codex runs only where its read canary prints
    REFUSED (ruling F35): a line that names such a command says so. Since wave M row M.4 one is
    offered under the two gates, `agents-debate seat --provider codex`: a line that names it may
    document it as running under that verdict, and may not offer it without (I-103, NEW-730). The
    read is one rule in the words of either language (``offered_without_the_verdict``, its cases
    below). It reads a physical line: a wrapped sentence says the verdict on the line that names
    the command."""
    root = Path(__file__).resolve().parents[1]
    docs = sorted(
        {root / guide for guide in GUIDES}  # every guide and template that names the switch, below
        | {root / "README.md", root / "README_zh.md", *sorted((root / "docs").glob("*.md"))}
        | {
            root / "tests" / "acceptance" / "README.md"
        }  # the acceptance guide names its probes (TRUTH-3-6)
    )
    bad = [
        f"{path.relative_to(root)}:{number}: {line.strip()}"
        for path in docs
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if offered_without_the_verdict(line)
    ]
    assert bad == []


@pytest.mark.parametrize(
    ("line", "held"),
    [
        # A Chinese guide that documents the command under the verdict, in either of its two wordings
        # or with the command as it is typed: accepted.
        (
            "`agents-debate seat` 以 `codex` 作为 `--provider` 时，没有设置这个开关，或探测未打印 REFUSED 时，该命令被拒绝。",
            False,
        ),
        (
            "把 `--provider` 换成 `codex` 时，条件是设置了 `AD_ENABLE_CODEX=1` 且其 Codex 读取探测打印 REFUSED。",
            False,
        ),
        (
            "运行 `agents-debate seat --agent NAME --provider codex`：只在 Codex 读取探测打印 REFUSED 的地方运行。",
            False,
        ),
        # One that offers it without the verdict: held.
        ("把 `--provider` 换成 `codex`，该席位的回合发言就运行在 Codex CLI 上。", True),
        (
            "运行 `agents-debate seat --agent NAME --provider codex`，接入席位的发言就在 Codex CLI 上运行。",
            True,
        ),
        ("`agents-debate seat` 以 `codex` 作为 `--provider` 时，无需等待探测结论即可运行。", True),
        # An English line: held where it offers the command, accepted where it says the refusal or the verdict.
        ("Run `agents-debate seat --provider codex` to seat an agent on this machine.", True),
        (
            "`--provider codex` is refused without `AD_ENABLE_CODEX=1` in the seat's own environment.",
            False,
        ),
        (
            "`agents-debate seat --provider codex` runs where `AD_ENABLE_CODEX=1` is set and its canary prints REFUSED.",
            False,
        ),
        # The CLI's usage line names the command too (``docs/api.md``), and is read as a line is.
        (
            "agents-debate seat --agent NAME --provider claude_code|codex [--once] [--seat-token-stdin]",
            True,
        ),
        # A line that names the switch or Codex and not the command is not read.
        ("The in-process `CodexProvider` asks the canary too before a debater starts.", False),
        ("进程内的 `CodexProvider` 在启动辩手前也会询问它。", False),
    ],
)
def test_a_line_that_names_the_command_says_the_verdict_in_either_language(line, held):
    """I-103 (NEW-730): the Chinese guides name the command in Chinese words and say the refusal
    as 拒绝, and a line that runs under the verdict has the canary's word, not `refused`."""
    assert offered_without_the_verdict(line) is held


#: The opt-in probes and the flag each needs (``tests/test_acceptance_probe_guards.py``).
PROBES = (
    ("d08_codex_http_failure_probe.py", "--confirm-local"),
    ("d08_codex_local_http_status_probe.py", "--confirm-local"),
    ("p05_codex_prompt_boundary_probe.py", "--confirm-live"),
    ("claude_debater_read_canary.py", "--confirm-live"),
    ("codex_debater_read_canary.py", "--confirm-live"),
    ("run_live_e03.py", "--confirm-live"),
)
#: The three that exercise the Codex CLI against local replies, in the guide's one block; the
#: Codex read canary is a live call of its own outside it, and the other two check Claude Code.
ON_CODEX = {name for name, _flag in PROBES[:3]}


def test_the_acceptance_guide_names_its_probes_and_no_variable_no_script_reads():
    """R3 lenses:TRUTH-3-6: the acceptance guide told a reader to export a browser path no script
    reads (PLAYWRIGHT_CHROMIUM_PATH), under a block whose one command was run_live_e03.py, a
    Claude Code check, presented as a Codex-backed probe. Every variable it names is read by a
    probe, each probe is named with its flag, and the Codex block holds the Codex probes alone."""
    root = Path(__file__).resolve().parents[1]
    scripts = root / "tests" / "acceptance" / "scripts"
    guide = (root / "tests" / "acceptance" / "README.md").read_text(encoding="utf-8")
    code = "\n".join(path.read_text(encoding="utf-8") for path in sorted(scripts.glob("*.py")))

    for name in re.findall(r"^export ([A-Z_]+)=", guide, flags=re.M):
        assert f'"{name}"' in code, name  # a probe reads it
    for probe, flag in PROBES:
        line = next((line for line in guide.splitlines() if probe in line), "")
        assert f"{probe} {flag}" in line, probe  # named, with the flag it needs
        if probe not in ON_CODEX:
            assert "Claude Code CLI" in line, probe  # never presented as a Codex probe
    block = guide.split("```bash")[1].split("```")[0]  # what the one block runs
    assert {probe for probe, _flag in PROBES if probe in block} == ON_CODEX
    assert "a Codex read canary prints REFUSED" in guide  # the one statement of ruling F35


#: Every guide and template that names the switch (R2 lenses:ADSEC-2).
GUIDES = (
    "AGENTS.md",
    "CLAUDE.md",
    "README.md",
    "README_zh.md",
    "docs/api.md",
    "docs/installation.md",
    "docs/installation_zh.md",
    "docs/DEPLOYMENT.md",
    "docs/architecture.md",
    "docs/learning/common_pitfalls.md",
    "ENVIRONMENT.md",
    ".env.example",
    "config/secrets.env.example",
)
#: What none of them says again: that the switch alone lets the provider run.
SWITCH_ALONE = (
    "runs only with `AD_ENABLE_CODEX=1`",
    "lets only the in-process",
    "refused unless `AD_ENABLE_CODEX=1`",
    "只在设置了 `AD_ENABLE_CODEX=1` 时运行",
    "且要设置 `AD_ENABLE_CODEX=1`",
)

#: Nor that one face still offers Codex (R3 lenses:ADSEC-5): the in-process engine refuses it too.
STILL_OFFERED = (
    "only in the in-process engine",
    "for the in-process engine",
    "Codex runs in a read-only sandbox",
    "只在进程内引擎中",
    "提供方（进程内引擎）",
)
#: Nor that no canary exists or that Codex is offered nowhere: both were true before wave L row
#: L.5 (2026-11-29) and are not since (I-082).
NO_CANARY = (
    "offered nowhere",
    "no Codex read canary",
    "REFUSED, and there is none",
    "no such canary",
    "offered by no runner",
    "本版本不提供 Codex",
    "本版不再提供",
    "无处提供",
    "一律拒绝",
    "尚无运行器提供",
)
#: The one statement in each language: the switch and the canary, both.
OPENS = {
    "en": "a Codex read canary prints REFUSED",
    "zh": "Codex 读取探测",  # ... 打印 REFUSED
}
ZH_GUIDES = ("README_zh.md", "docs/installation_zh.md")


@pytest.mark.parametrize("guide", GUIDES)
def test_a_guide_that_names_the_switch_says_the_canary_must_print_refused_too(guide):
    """R2 lenses:ADSEC-2, TRUTH-2, CRITIC-2: the guides said the in-process CodexProvider runs
    on AD_ENABLE_CODEX=1 alone. Ruling F35: never offered, even with the switch, until a Codex
    read canary prints REFUSED. R3 lenses:ADSEC-5: no guide puts Codex back into the in-process
    engine alone. Since wave L row L.5 the canary exists, so no guide says there is none."""
    text = (ROOT / guide).read_text(encoding="utf-8")
    assert "AD_ENABLE_CODEX" in text
    statement = OPENS["zh" if guide in ZH_GUIDES else "en"]
    assert statement in text and "REFUSED" in text, statement  # the switch and the canary, both
    for claimed in SWITCH_ALONE + STILL_OFFERED + NO_CANARY:
        assert claimed not in text, claimed


#: What the seven English passages say of the seat's gate, and the Chinese one in its own words.
SEAT = ("`agents-debate seat --provider codex`", "own process", "first turn")
SEAT_ZH = ("`agents-debate seat` 以 `codex` 作为 `--provider`", "自己的进程", "进入循环前")
#: The eight passages that name the processes that ask the Codex read canary, and what each says
#: of the seat's own gate (I-103, NEW-731; wave N row N.3). The moment is the command's own
#: (``seat``, ``agents_debate/faces/compose.py``): the switch is read before anything is asked, then
#: the token, then the canary, with the runner's words and exit 1 while it prints other than
#: REFUSED, and only then the loop whose first call asks for a turn (``tests/test_seat_codex.py``).
ASKERS = {
    "AGENTS.md": SEAT,
    "CLAUDE.md": SEAT,
    "ENVIRONMENT.md": SEAT,
    ".env.example": SEAT,
    "docs/architecture.md": SEAT,
    "docs/installation.md": SEAT,
    "docs/learning/common_pitfalls.md": SEAT,
    "docs/installation_zh.md": SEAT_ZH,
}


@pytest.mark.parametrize("guide", sorted(ASKERS))
def test_a_passage_that_names_the_askers_names_the_seat_s_gate_too(guide):
    """NEW-731: each passage named the runner, the service and the in-process provider among the
    processes that wait for the canary's verdict, and not `agents-debate seat`, which asks it in
    its own process since wave M row M.4. A passage that names the askers names them all."""
    text = (ROOT / guide).read_text(encoding="utf-8")
    for said in ASKERS[guide]:
        assert said in text, f"{guide} does not say: {said}"
