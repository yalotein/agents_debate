import os
import json
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

CLI_SUBPROCESS_TIMEOUT_SECONDS = 45


def _pid_is_running(pid):
    """Return whether a PID is live, treating an orphaned zombie as stopped."""
    stat_path = Path(f"/proc/{pid}/stat")
    try:
        if stat_path.exists():
            state = stat_path.read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0]
            return state != "Z"
    except (FileNotFoundError, ProcessLookupError):
        # The proc entry may disappear between path lookup and stat/read.
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_pid_is_running_handles_procfs_entry_disappearing_during_exists(monkeypatch):
    def disappearing_entry(_path):
        raise ProcessLookupError("process exited during /proc lookup")

    monkeypatch.setattr(Path, "exists", disappearing_entry)
    assert _pid_is_running(12345) is False


def _wait_for_process_exit(pid, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _pid_is_running(pid):
            return True
        time.sleep(0.05)
    return not _pid_is_running(pid)


@pytest.mark.parametrize(
    ("provider", "keys", "moderator_key", "warns"),
    [
        (None, {}, None, True),
        (None, {"MINIMAX_API_KEY": "mini"}, None, True),
        (None, {"OPENROUTER_API_KEY": "or"}, None, False),
        ("minimax", {"MINIMAX_API_KEY": "mini"}, None, False),
        ("openai", {"OPENROUTER_API_KEY": "or"}, None, True),
        ("not-a-provider", {}, "explicit", False),
        ("not-a-provider", {}, None, True),
    ],
)
def test_cli_flow_llm_warning_requires_selected_provider_key(
    monkeypatch, provider, keys, moderator_key, warns
):
    import agents_debate.cli as cli

    for name in (
        "OPENROUTER_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "MINIMAX_API_KEY",
        "MODERATOR_LLM_PROVIDER",
        "MODERATOR_LLM_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    for name, value in keys.items():
        monkeypatch.setenv(name, value)
    if provider is not None:
        monkeypatch.setenv("MODERATOR_LLM_PROVIDER", provider)
    if moderator_key is not None:
        monkeypatch.setenv("MODERATOR_LLM_API_KEY", moderator_key)

    class ReadyClaudeProvider:
        def readiness(self):
            return True, "ready"

        def cleanup(self):
            pass

    warnings = []
    monkeypatch.setattr(cli, "create_provider", lambda *_a, **_k: ReadyClaudeProvider())
    monkeypatch.setattr(cli, "print_warning", warnings.append)

    assert cli.check_environment() is True
    assert any("No flow-control LLM configured" in item for item in warnings) is warns


def test_quick_cli_rejects_out_of_range_rounds_before_backend_check():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "agents_debate",
            "--quick",
            "example topic",
            "--rounds",
            "0",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=CLI_SUBPROCESS_TIMEOUT_SECONDS,
    )

    assert result.returncode == 2
    assert "--rounds must be between 1 and 20" in result.stderr
    assert "Traceback" not in result.stderr
    assert "agents_debate - Multi-Agent Debate Platform" not in result.stdout


@pytest.mark.parametrize(
    ("option", "value", "expected_error"),
    [
        ("--agents", "missing-stance", "invalid --agents value"),
        ("--agents", "Alice:maybe", "invalid --agents value"),
        ("--agents", "Alice:support:Role:robot", "invalid --agents value"),
        ("--human", "Alice:maybe", "invalid --human value"),
        ("--human", "Alice:support:Role:extra", "invalid --human value"),
    ],
)
def test_quick_cli_rejects_invalid_agent_specs_before_backend_check(option, value, expected_error):
    result = subprocess.run(
        [sys.executable, "-m", "agents_debate", "--quick", "example topic", option, value],
        capture_output=True,
        text=True,
        check=False,
        timeout=CLI_SUBPROCESS_TIMEOUT_SECONDS,
    )

    assert result.returncode == 2
    assert expected_error in result.stderr
    assert "Traceback" not in result.stderr
    assert "agents_debate - Multi-Agent Debate Platform" not in result.stdout


@pytest.mark.parametrize(
    ("arguments", "expected_rounds", "expected_agents"),
    [
        (["topic"], 5, None),
        (
            ["topic", "--rounds", "1", "--agents", "Alice:support:Pro:ai", "Bob:oppose:Con:ai"],
            1,
            [
                {"name": "Alice", "stance": "support", "role": "Pro", "is_human": False},
                {"name": "Bob", "stance": "oppose", "role": "Con", "is_human": False},
            ],
        ),
        (
            [
                "topic",
                "--rounds",
                "20",
                "--agents",
                "Alice:neutral:Reviewer:h",
                "--human",
                "Chair:support:Moderator",
            ],
            20,
            [
                {"name": "Alice", "stance": "neutral", "role": "Reviewer", "is_human": True},
                {"name": "Chair", "stance": "support", "role": "Moderator", "is_human": True},
            ],
        ),
    ],
)
def test_quick_cli_accepts_valid_round_and_participant_combinations(
    monkeypatch, arguments, expected_rounds, expected_agents
):
    from types import SimpleNamespace

    from agents_debate import cli

    calls = []
    monkeypatch.setattr(sys, "argv", ["agents-debate", *arguments])
    monkeypatch.setattr(cli, "check_environment", lambda *_: True)
    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli, "print_success", lambda *_args: None)
    monkeypatch.setattr(cli, "console", SimpleNamespace(print=lambda *_args, **_kwargs: None))
    monkeypatch.setattr(
        cli,
        "quick_debate",
        lambda topic, agents, rounds, **_kwargs: calls.append((topic, agents, rounds))
        or {"success": True, "conclusion": "local fixture"},
    )

    cli.quick_mode()

    assert calls == [("topic", expected_agents, expected_rounds)]


@pytest.mark.parametrize("arguments", [[], ["--demo"]])
def test_interactive_and_demo_exit_nonzero_when_backend_is_missing(arguments):
    environment = os.environ.copy()
    environment["PATH"] = "/usr/bin"
    for key in (
        "OPENROUTER_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "MINIMAX_API_KEY",
    ):
        environment.pop(key, None)

    result = subprocess.run(
        [sys.executable, "-m", "agents_debate", *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
        env=environment,
        input="1\n" if "--demo" in arguments else "A test topic\n",
    )

    output = result.stdout + result.stderr
    assert result.returncode == 1
    assert "Claude Code CLI was not found on PATH" in output
    assert "Traceback" not in output


@pytest.mark.parametrize("arguments", [[], ["--demo"]])
def test_interactive_and_demo_handle_non_tty_eof_without_traceback(arguments, tmp_path):
    # The CLI check now runs before the first prompt, so a logged-in fake CLI
    # is needed to reach the prompt. Closed input is a usage error: exit 2.
    fake_claude = tmp_path / "claude"
    fake_claude.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        "print('{\"loggedIn\":true}' if sys.argv[1:] == ['auth', 'status'] else '2.0.0')\n",
        encoding="utf-8",
    )
    fake_claude.chmod(fake_claude.stat().st_mode | stat.S_IXUSR)
    result = subprocess.run(
        [sys.executable, "-m", "agents_debate", *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
        input="",
        env={**os.environ, "PATH": f"{tmp_path}:/usr/bin", "PYTHON_DOTENV_DISABLED": "1"},
    )

    assert result.returncode == 2
    assert "Input closed; exiting without starting a debate." in result.stdout
    assert "Traceback" not in result.stdout + result.stderr


@pytest.mark.parametrize(
    ("arguments", "expected_error"),
    [
        (["--quik", "topic", "--rounds", "1"], "unrecognized arguments: --quik"),
        (["--qui", "topic"], "unrecognized arguments: --qui"),
        (["--version"], "unrecognized arguments: --version"),
        (["--rounds", "3"], "--rounds: only valid with a topic"),
        (["--quick"], "--quick needs a topic"),
        (["--demo", "topic"], "--demo takes no topic"),
        (["topic", "--rounds", "0"], "--rounds must be between 1 and 20"),  # bare topic = quick
    ],
)
def test_cli_rejects_unknown_or_misplaced_arguments_with_exit_2(arguments, expected_error):
    """Review RC-25 / R5: a typo used to exit 0 and run nothing."""
    result = subprocess.run(
        [sys.executable, "-m", "agents_debate", *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=CLI_SUBPROCESS_TIMEOUT_SECONDS,
        stdin=subprocess.DEVNULL,
    )

    assert result.returncode == 2
    assert expected_error in result.stderr
    assert "agents_debate - Multi-Agent Debate Platform" not in result.stdout


@pytest.mark.parametrize("mode", ["interactive_mode", "demo_mode"])
def test_cli_check_runs_before_any_prompt(monkeypatch, mode):
    """Review DTR-12: no question is asked when the CLI is missing."""
    from types import SimpleNamespace

    from agents_debate import cli

    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli, "check_environment", lambda *_: False)
    monkeypatch.setattr(
        cli,
        "console",
        SimpleNamespace(
            print=lambda *_a, **_k: None, input=lambda *_a: pytest.fail("prompted first")
        ),
    )

    with pytest.raises(SystemExit) as exited:
        getattr(cli, mode)()

    assert exited.value.code == 1


def test_interactive_with_human_debater_starts_no_control_reader(monkeypatch):
    """Review DIFC-08: one reader on the terminal when a human debates."""
    from types import SimpleNamespace

    from agents_debate import cli

    inputs = iter(["topic", "", "Alice,support,Expert,human", "Bob,oppose,Critic,ai", "", "1"])
    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli, "check_environment", lambda *_: True)
    monkeypatch.setattr(
        cli,
        "console",
        SimpleNamespace(print=lambda *_a, **_k: None, input=lambda *_a: next(inputs)),
    )
    monkeypatch.setattr(cli.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(
        cli.threading, "Thread", lambda *_a, **_k: pytest.fail("control reader started")
    )

    class Orchestrator:
        def __init__(self, **_kwargs):
            pass

        def setup(self, _config):
            pass

        def run_debate(self):
            return {"success": True}

    monkeypatch.setattr(cli, "DebateOrchestrator", Orchestrator)

    cli.interactive_mode()


def test_quick_cli_first_run_needs_no_optional_service_credentials(tmp_path):
    root = Path(__file__).resolve().parents[1]
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_claude = fake_bin / "claude"
    fake_claude.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "if sys.argv[1:] == ['--version']:\n"
        "    print('2.0.0')\n"
        "elif sys.argv[1:] == ['auth', 'status']:\n"
        "    print('{\"loggedIn\":true}')\n"
        "elif sys.argv[1] == '-p':\n"
        "    sys.stdin.read()\n"
        "    speech = '[POSITION] I support this option. [ARGUMENT] It is a useful first step. '\n"
        "    speech += '[EVIDENCE] This is a local test fixture.'\n"
        "    print(json.dumps({'type':'result','result':speech,'num_turns':1}))\n"
        "else:\n"
        "    raise SystemExit('unexpected fake CLI invocation')\n",
        encoding="utf-8",
    )
    fake_claude.chmod(fake_claude.stat().st_mode | stat.S_IXUSR)
    output_dir = tmp_path / "archive"
    environment = {
        "PATH": f"{fake_bin}:/usr/bin",
        "HOME": str(tmp_path),
        "LANG": "C.UTF-8",
        "PYTHONPATH": str(root),
        "PYTHON_DOTENV_DISABLED": "1",
        "AGENTS_DEBATE_OUTPUTS_DIR": str(output_dir),
    }

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "agents_debate",
            "--quick",
            "Should a first-run install need optional integrations?",
            "--rounds",
            "1",
            "--agents",
            "Alice:support:Proponent:ai",
            "Bob:oppose:Opponent:ai",
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "No flow-control LLM configured" in result.stdout + result.stderr
    assert "Debate completed!" in result.stdout
    archives = list(output_dir.glob("*.json"))
    assert len(archives) == 1
    archive = json.loads(archives[0].read_text(encoding="utf-8"))
    assert archive["metadata"]["status"] == "completed"
    assert {message["agent"] for message in archive["messages"]} >= {"Alice", "Bob", "Judge"}


@pytest.mark.parametrize("received_signal", [signal.SIGINT, signal.SIGTERM])
def test_cli_signal_reaps_inflight_provider_process_tree(tmp_path, received_signal):
    root = Path(__file__).resolve().parents[1]
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    marker = tmp_path / "provider-process.json"
    group_marker = tmp_path / "provider-group.txt"
    fake_claude = fake_bin / "claude"
    fake_claude.write_text(
        f"#!{sys.executable}\n"
        "import json, os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "if sys.argv[1:] == ['--version']:\n"
        "    print('2.0.0')\n"
        "elif sys.argv[1:] == ['auth', 'status']:\n"
        "    print('{\"loggedIn\":true}')\n"
        "elif '-p' in sys.argv:\n"
        "    sys.stdin.read()\n"
        f"    Path({str(group_marker)!r}).write_text(str(os.getpid()), encoding='utf-8')\n"
        "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'])\n"
        f"    Path({str(marker)!r}).write_text(json.dumps({{"
        "        'provider_pid': os.getpid(), 'child_pid': child.pid, 'scratch_dir': os.getcwd()"
        "    }), encoding='utf-8')\n"
        "    time.sleep(300)\n"
        "else:\n"
        "    raise SystemExit('unexpected fake CLI invocation')\n",
        encoding="utf-8",
    )
    fake_claude.chmod(fake_claude.stat().st_mode | stat.S_IXUSR)
    environment = {
        "PATH": f"{fake_bin}:/usr/bin",
        "HOME": str(tmp_path),
        "LANG": "C.UTF-8",
        "PYTHONPATH": str(root),
        "PYTHON_DOTENV_DISABLED": "1",
        "AGENTS_DEBATE_OUTPUTS_DIR": str(tmp_path / "archives"),
    }
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "agents_debate",
            "--quick",
            "signal cleanup test",
            "--rounds",
            "1",
            "--agents",
            "Alice:support:Proponent:ai",
            "Bob:oppose:Opponent:ai",
        ],
        cwd=tmp_path,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    provider_group = None
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not marker.exists() and process.poll() is None:
            time.sleep(0.05)
        if not marker.exists():
            if group_marker.exists():
                provider_group = int(group_marker.read_text(encoding="utf-8"))
                try:
                    os.killpg(provider_group, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.kill()
            stdout, stderr = process.communicate(timeout=5)
            pytest.fail(
                f"fake provider never started (exit={process.returncode}): {stdout}{stderr}"
            )

        state = json.loads(marker.read_text(encoding="utf-8"))
        provider_pid = state["provider_pid"]
        child_pid = state["child_pid"]
        provider_group = os.getpgid(provider_pid)
        scratch_dir = Path(state["scratch_dir"])
        assert scratch_dir.exists()

        process.send_signal(received_signal)
        process.communicate(timeout=10)

        assert process.returncode == -received_signal
        assert _wait_for_process_exit(provider_pid)
        assert _wait_for_process_exit(child_pid)
        assert not scratch_dir.exists()
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=5)
        if provider_group is None and group_marker.exists():
            provider_group = int(group_marker.read_text(encoding="utf-8"))
        if provider_group is not None:
            try:
                os.killpg(provider_group, signal.SIGKILL)
            except ProcessLookupError:
                pass


def test_console_script_and_module_entrypoints_have_matching_behavior(tmp_path):
    root = Path(__file__).resolve().parents[1]
    console_script = Path(sys.executable).with_name("agents-debate")
    if not console_script.is_file():
        pytest.skip("the console script is unavailable in this Python environment")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_claude = fake_bin / "claude"
    fake_claude.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "if sys.argv[1:] == ['--version']:\n"
        "    print('2.0.0')\n"
        "elif sys.argv[1:] == ['auth', 'status']:\n"
        "    print('{\"loggedIn\":true}')\n"
        "elif '-p' in sys.argv:\n"
        "    sys.stdin.read()\n"
        "    speech = '[POSITION] This option is useful. [ARGUMENT] It is a local fixture. '\n"
        "    speech += '[EVIDENCE] No external model was used.'\n"
        "    print(json.dumps({'type': 'result', 'result': speech, 'num_turns': 1}))\n"
        "else:\n"
        "    raise SystemExit(3)\n",
        encoding="utf-8",
    )
    fake_claude.chmod(fake_claude.stat().st_mode | stat.S_IXUSR)
    environment = {
        "PATH": f"{fake_bin}:/usr/bin",
        "HOME": str(tmp_path),
        "LANG": "C.UTF-8",
        "PYTHONPATH": str(root),
        "PYTHON_DOTENV_DISABLED": "1",
    }
    commands = {
        "console": [str(console_script)],
        "module": [sys.executable, "-m", "agents_debate"],
    }
    summaries = {}

    for entrypoint, command in commands.items():
        help_result = subprocess.run(
            [*command, "--help"],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        assert help_result.returncode == 0
        assert all(
            option in help_result.stdout
            for option in ("--quick", "--demo", "-h", "--rounds", "--agents", "--human")
        )

        invalid_result = subprocess.run(
            [*command, "--quick", "topic", "--rounds", "0"],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        assert invalid_result.returncode == 2
        assert "--rounds must be between 1 and 20" in invalid_result.stderr
        assert "Traceback" not in invalid_result.stderr

        output_dir = tmp_path / f"archives-{entrypoint}"
        run_result = subprocess.run(
            [
                *command,
                "--quick",
                "CLI entrypoint parity probe",
                "--rounds",
                "1",
                "--agents",
                "Alice:support:Pro:ai",
                "Bob:oppose:Con:ai",
            ],
            cwd=tmp_path,
            env={**environment, "AGENTS_DEBATE_OUTPUTS_DIR": str(output_dir)},
            capture_output=True,
            text=True,
            check=False,
            timeout=45,
        )
        assert run_result.returncode == 0, run_result.stdout + run_result.stderr
        assert "Debate completed!" in run_result.stdout
        archives = list(output_dir.glob("*.json"))
        assert len(archives) == 1
        archive = json.loads(archives[0].read_text(encoding="utf-8"))
        assert archive["metadata"]["status"] == "completed"
        summaries[entrypoint] = (
            len(archive["messages"]),
            sorted({message["agent"] for message in archive["messages"]}),
        )

    assert summaries["console"] == summaries["module"]
