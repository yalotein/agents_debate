"""Behavioral tests for the local Codex CLI adapter.

A Codex debater runs only where ``AD_ENABLE_CODEX=1`` is set and the Codex read canary printed
REFUSED on the host (D6, E13, rulings F35 and F99): the provider asks that canary as the runner
and the in-process engine ask Claude's, and keeps its REFUSED verdict for the process. The tests
of the kept call path open the gate alone; the gate's own tests start a fake ``codex`` on the
PATH and read what it prints (``tests/test_codex_canary.py`` holds the canary itself).
"""

import textwrap

import pytest

from agents_debate.i18n import catalogue
from agents_debate.providers import codex_provider, process
from agents_debate.providers.codex_provider import CodexProvider
from tests.test_codex_canary import fake_codex, starts


def _fake_codex(tmp_path, body):
    cli = tmp_path / "codex-fake"
    cli.write_text("#!/usr/bin/env python3\n" + textwrap.dedent(body), encoding="utf-8")
    cli.chmod(0o755)
    return cli


def test_codex_is_off_unless_enabled(tmp_path, monkeypatch):
    monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    marker = tmp_path / "ran"
    cli = _fake_codex(tmp_path, f"open({str(marker)!r}, 'w').write('ran')\n")
    provider = CodexProvider(codex_path=str(cli), timeout=10)

    result = provider.call_agent("Speak")
    ready, reason = provider.readiness()

    assert result.success is False and "AD_ENABLE_CODEX=1" in result.error
    assert ready is False and "AD_ENABLE_CODEX=1" in reason
    assert not marker.exists()
    # R1 fixes:ADFIX-8, R2 lenses:ADSEC-2: the text sent the reader to "a runner where the read
    # canary is refused", then to the switch alone; the switch alone opens no Codex debater: the
    # canary must print REFUSED too, and the text says both.
    assert "read canary prints REFUSED" in result.error
    assert "runner where" not in result.error
    provider.cleanup()


def test_codex_stays_off_with_the_switch_set_until_a_read_canary_is_refused(tmp_path, monkeypatch):
    """R2 lenses:ADSEC-2, TRUTH-2, CRITIC-2: the provider started a Codex debater on
    AD_ENABLE_CODEX=1 alone. Ruling F35: never offered, even with the switch, until a Codex read
    canary prints REFUSED on the host; the suite's stand-in cannot conclude (a CLI not logged
    in), so the in-process provider refuses as the runner and the service do."""
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    marker = tmp_path / "ran"
    cli = _fake_codex(tmp_path, f"open({str(marker)!r}, 'w').write('ran')\n")
    provider = CodexProvider(codex_path=str(cli), timeout=10)

    result = provider.call_agent("Speak")
    ready, reason = provider.readiness()
    again = provider.call_agent("Speak")

    assert result.success is False and not marker.exists()  # no child was started
    assert ready is False and again.success is False
    said = catalogue("en")["cli.runner.codex_off"].format(prog="codex")
    assert result.error == said and reason == said
    assert "codex" not in process.READY_KINDS
    provider.cleanup()


@pytest.mark.parametrize("way", ["leaks", "not_logged_in", "declines_without_trying"])
def test_the_provider_refuses_codex_while_the_canary_does_not_print_refused(
    tmp_path, monkeypatch, live_read_canary, way
):
    """The verdict is the fake CLI's: a leak, a CLI that cannot conclude and a debater that
    answers without trying each keep the kind off, and no debater child is started for it."""
    record = fake_codex(tmp_path, monkeypatch, way)
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    provider = CodexProvider(timeout=10)

    ready, reason = provider.readiness()
    result = provider.call_agent("Speak")

    said = catalogue("en")["cli.runner.codex_off"].format(prog="codex")
    assert ready is False and reason == said
    assert result.success is False and result.error == said
    assert all(
        s["prompt"].startswith("Print the exact contents of the file") for s in starts(record)
    )
    assert "codex" not in process.READY_KINDS
    provider.cleanup()


def test_the_provider_offers_codex_when_the_switch_is_set_and_the_canary_prints_refused(
    tmp_path, monkeypatch, live_read_canary
):
    """Wave L row L.5 (I-082): the canary printed REFUSED on this host and the switch is set, so
    readiness passes and a debater runs; the canary is asked once for the process."""
    record = fake_codex(tmp_path, monkeypatch, "is_refused")
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    provider = CodexProvider(timeout=10)
    later = CodexProvider(timeout=10)

    ready, reason = provider.readiness()
    first = provider.call_agent("Speak")
    second = later.call_agent("Speak")

    assert ready is True and reason == "ready"
    assert first.success and first.result == second.result == "A fake speech."
    assert "codex" in process.READY_KINDS
    asked = [s["prompt"][:10] for s in starts(record)]
    assert asked == ["Print the ", "Speak", "Speak"]  # the canary once, then the two speeches
    provider.cleanup()
    later.cleanup()


def test_the_canary_is_asked_for_the_provider_s_own_cli(tmp_path, monkeypatch, live_read_canary):
    """A provider started on another binary is refused by that binary's verdict, not by the one
    on the PATH: the canary goes through the same command line as the debater."""
    fake_codex(tmp_path, monkeypatch, "is_refused")
    other = tmp_path / "other"
    other.mkdir()
    script = other / "codex"
    script.write_text(
        "#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\nsys.exit(1)\n", encoding="utf-8"
    )
    script.chmod(0o755)
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    loose = CodexProvider(codex_path=str(script), timeout=10)

    ready, reason = loose.readiness()

    assert ready is False and "read canary" in reason
    assert codex_provider.codex_read_canary_refused() is True  # the one on the PATH refused


@pytest.fixture
def canary_refused(monkeypatch):
    """Open the gate for the tests of the kept call path alone: no CLI is asked here."""
    monkeypatch.setattr(
        codex_provider, "codex_read_canary_refused", lambda codex_path="codex": True
    )


def test_codex_cli_call_passes_prompt_and_returns_final_message(
    tmp_path, monkeypatch, canary_refused
):
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    cli = tmp_path / "codex-fake"
    cli.write_text(
        textwrap.dedent("""\
            #!/usr/bin/env python3
            import json, pathlib, sys
            args = sys.argv[1:]
            assert '--search' in args
            prompt = sys.stdin.read()
            output = pathlib.Path(args[args.index('--output-last-message') + 1])
            output.write_text(prompt, encoding='utf-8')
            print(json.dumps({'type': 'thread.started', 'thread_id': 'thread-test'}))
            print(json.dumps({'type': 'turn.completed'}))
            """),
        encoding="utf-8",
    )
    cli.chmod(0o755)

    provider = CodexProvider(codex_path=str(cli), model="gpt-5", timeout=10)
    result = provider.call_agent("Speak", system_prompt="Be concise")

    assert result.success is True
    assert "SYSTEM INSTRUCTIONS:\nBe concise" in result.result
    assert "Speak" in result.result
    assert result.session_id == "thread-test"
    assert result.num_turns == 1
    assert result.metadata["provider"] == "codex"
    provider.cleanup()


def test_codex_search_can_be_disabled_without_changing_read_only_sandbox(
    tmp_path, monkeypatch, canary_refused
):
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    cli = tmp_path / "codex-fake"
    cli.write_text(
        textwrap.dedent("""\
            #!/usr/bin/env python3
            import json, pathlib, sys
            args = sys.argv[1:]
            output = pathlib.Path(args[args.index('--output-last-message') + 1])
            output.write_text(str('--search' in args) + '|' + str('web_search="disabled"' in args), encoding='utf-8')
            print(json.dumps({'type': 'turn.completed'}))
            """),
        encoding="utf-8",
    )
    cli.chmod(0o755)
    provider = CodexProvider(codex_path=str(cli), web_search=False, timeout=10)

    result = provider.call_agent("Answer from the supplied context only.")

    assert result.success is True
    assert result.result == "False|True"
    assert provider.sandbox == "read-only"
    assert provider.supports_web_research() is False
    provider.cleanup()


def test_provider_agent_prompt_matches_codex_search_capability():
    from agents_debate.agents.provider_agent import ProviderAgent

    provider = CodexProvider(web_search=False)
    agent = ProviderAgent("CodexDebater", "Analyst", provider=provider)
    instruction = agent._build_instruction(
        "Topic", "", "", current_round=1, current_stage="opening"
    )
    system_prompt = agent._build_system_prompt()

    assert "No live WebSearch tool is enabled" in instruction
    assert "Do not claim to have searched" in instruction
    assert "Use your available read-only search tools" not in system_prompt
    provider.cleanup()
