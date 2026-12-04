"""The shared child-process runner, proven once against every CLI provider (RC-09).

Each case runs a fake CLI script through the provider's real call path, so a
third provider added to ``CALLS`` gets the same proof: timeout, stop, non-zero
exit, large output, invalid encoding, a child that never reads stdin, a stop
that lands before the handle is published, the runner's cancel and child slots, the child
environment, and the spawn line each start logs (I-072).
"""

import json
import logging
import os
import stat
import subprocess
import threading
import time

import pytest

from agents_debate.providers import claude_code_provider, codex_provider, process
from agents_debate.providers.base import validate_agent_result
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.providers.codex_provider import CodexProvider

# Spawns a descendant that inherits stdout, appends its PID to the marker, then
# both sleep. Killing only the parent would leave the pipe held open.
SPAWNER_SCRIPT = """#!/usr/bin/env bash
echo '{"type":"result","result":"STALE_GHOST_OUTPUT"}'
sleep 60 &
echo $! >> "$FAKE_MARKER"
sleep 60
"""

# kind of provider, how to make it, which method makes one call
CALLS = {
    "claude": ("claude", "call_agent"),
    "claude-stream": ("claude", "call_agent_streaming"),
    "codex": ("codex", "call_agent"),
}


def pid_alive(pid: int) -> bool:
    """True only while the process runs; a killed, unreaped zombie counts as dead."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:  # Linux: read the state from procfs
        with open(f"/proc/{pid}/stat") as f:
            state = f.read().rsplit(")", 1)[1].split()[0]
        return state != "Z"
    except OSError:
        pass
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    state = out.stdout.strip()
    return bool(state) and not state.startswith("Z")


def wait_for_marker(marker, seconds: float = 30.0):
    """Wait for the fake CLI to publish a PID (first exec can be slow on a busy host)."""
    for _ in range(int(seconds / 0.1)):
        if marker.exists() and marker.read_text().strip():
            break
        time.sleep(0.1)
    return marker.exists()


def wait_for_death(pid: int, seconds: float = 20.0):
    """Wait until pid is dead (killpg delivery and reaping are not synchronous)."""
    for _ in range(int(seconds / 0.1)):
        if not pid_alive(pid):
            return True
        time.sleep(0.1)
    return False


@pytest.fixture(params=sorted(CALLS))
def cli(request, tmp_path, monkeypatch):
    """Return make(script, timeout) -> (call, provider, marker) for one provider."""
    kind, method = CALLS[request.param]
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    # The call path is under test here, so the gate is opened for it alone: no Codex read
    # canary is asked (the suite's stand-in cannot conclude; ruling F35).
    monkeypatch.setattr(
        codex_provider, "codex_read_canary_refused", lambda codex_path="codex": True
    )
    # A timed-out Claude call is retried once; do not wait for the backoff.
    monkeypatch.setattr(claude_code_provider, "_claude_retry_backoff", lambda _a: None)
    marker = tmp_path / "marker"
    providers = []

    def make(script: str, timeout: int = 5):
        path = tmp_path / f"fake-{kind}"
        path.write_text(script.replace("$FAKE_MARKER", str(marker)))
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        if kind == "claude":
            provider = ClaudeCodeProvider(claude_path=str(path), timeout=timeout)
        else:
            provider = CodexProvider(codex_path=str(path), timeout=timeout)
        providers.append(provider)
        return getattr(provider, method), provider, marker

    make.kind = kind
    yield make
    for provider in providers:
        provider.cleanup()


def _failed(result) -> None:
    assert result.success is False
    assert result.result == ""
    assert validate_agent_result(result) is None


def test_timeout_fires_and_kills_the_process_tree(cli):
    call, _, marker = cli(SPAWNER_SCRIPT, timeout=1)

    result = call("say something")

    _failed(result)
    assert (
        result.error == "AGENT_TIMEOUT"
    )  # the outcome's code (ADENG-7), not the runner's sentence
    pids = [int(line) for line in marker.read_text().split()]
    assert pids and all(wait_for_death(pid) for pid in pids), "timeout left a descendant alive"


def test_stop_kills_the_tree_and_discards_partial_output(cli):
    call, provider, marker = cli(SPAWNER_SCRIPT, timeout=30)
    outcome = {}
    thread = threading.Thread(target=lambda: outcome.setdefault("result", call("speak")))
    thread.start()
    try:
        assert wait_for_marker(marker), "fake CLI never started"
        child_pid = int(marker.read_text().split()[0])
        assert pid_alive(child_pid)
        provider.stop()
        thread.join(timeout=15)
        assert not thread.is_alive(), "the call did not return after stop()"
    finally:
        provider.cleanup()
        thread.join(timeout=15)

    assert wait_for_death(child_pid), "a descendant survived stop()"
    _failed(outcome["result"])
    assert "STALE_GHOST_OUTPUT" not in outcome["result"].result
    assert marker.read_text().split() == [str(child_pid)]  # no retry after a stop


def test_stop_before_the_handle_is_published_is_honoured(cli, monkeypatch):
    call, provider, _ = cli("#!/usr/bin/env bash\nsleep 60\n", timeout=30)
    real_popen = subprocess.Popen

    def popen_then_stop(*args, **kwargs):
        proc = real_popen(*args, **kwargs)
        provider.stop()  # lands after Popen, before the runner stores the handle
        return proc

    monkeypatch.setattr(process.subprocess, "Popen", popen_then_stop)
    started = time.monotonic()

    _failed(call("speak"))
    assert time.monotonic() - started < 5


def test_the_runners_cancel_survives_begin_call(cli):
    """NEW-022: a stop between the pre-check and begin_call() is not cleared away."""
    call, provider, marker = cli("#!/usr/bin/env bash\necho 1 >> $FAKE_MARKER\nsleep 60\n", 30)
    provider._process.cancel = threading.Event()
    provider._process.cancel.set()  # the runner's per-debate cancel, set before the call
    started = time.monotonic()

    _failed(call("speak"))
    assert time.monotonic() - started < 5
    assert not marker.exists(), "the CLI started after the stop"


def test_a_call_waiting_for_a_child_slot_gives_up_on_a_stop(cli, monkeypatch):
    call, provider, marker = cli("#!/usr/bin/env bash\necho 1 >> $FAKE_MARKER\n", 30)
    monkeypatch.setattr(process, "CHILD_SLOTS", threading.Semaphore(0))  # every slot taken
    provider._process.cancel = threading.Event()
    threading.Timer(0.3, provider._process.cancel.set).start()

    _failed(call("speak"))
    assert not marker.exists()


def test_nonzero_exit_is_a_failure_even_with_a_result_on_stdout(cli):
    call, _, _ = cli(
        '#!/usr/bin/env bash\necho \'{"type":"result","result":"must not be accepted"}\'\nexit 23\n'
    )

    result = call("say something")

    _failed(result)
    assert result.error.endswith('exited with status 23; it said "must not be accepted"')


def test_a_failed_cli_s_own_words_reach_the_error_as_one_short_quoted_line(cli):
    """NEW-170: "Not logged in" is in the result event, not on stderr; it is untrusted text."""
    words = "Not logged in \\u00b7 Please run /login\\n\\u001b[2J" + "x" * 400
    call, _, _ = cli(
        f'#!/usr/bin/env bash\necho \'{{"type":"result","is_error":true,"result":"{words}"}}\''
        "\nexit 1\n"
    )

    error = call("say something").error

    assert "exited with status 1; it said " in error
    said = error.split("; it said ", 1)[1]
    assert said.startswith('"Not logged in · Please run /login [2J') and said.endswith('x"')
    assert len(said) == 302 and "\n" not in said and "\x1b" not in said


def test_output_over_the_cap_is_refused(cli, monkeypatch):
    monkeypatch.setattr(process, "MAX_OUTPUT_BYTES", 64)
    call, _, _ = cli("#!/usr/bin/env python3\nprint('x' * 128)\n")

    result = call("say something")

    _failed(result)
    assert result.error.endswith("output exceeded the 64-byte limit")


def test_invalid_encoding_is_a_failure(cli):
    call, _, _ = cli("#!/usr/bin/env python3\nimport sys\nsys.stdout.buffer.write(b'\\xff')\n")

    result = call("say something")

    _failed(result)
    assert result.error.endswith("output was not valid UTF-8")


def test_a_child_that_never_reads_stdin_still_times_out(cli):
    call, _, _ = cli("#!/usr/bin/env bash\nsleep 60\n", timeout=1)
    started = time.monotonic()

    result = call("x" * (1024 * 1024))  # far beyond any pipe buffer

    assert time.monotonic() - started < 10
    _failed(result)
    assert (
        result.error == "AGENT_TIMEOUT"
    )  # the outcome's code (ADENG-7), not the runner's sentence


LOGIN_NAMES = {
    # Ruling F18: the Claude CLI's own login and its endpoint reach its child.
    "claude": {
        "CLAUDE_CODE_OAUTH_TOKEN",
        "CLAUDE_CONFIG_DIR",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
    },
    "codex": {"CODEX_HOME"},
}
NEVER_PASSED = {
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "MINIMAX_API_KEY",
    "DATABASE_URL",
    "AD_DSN",
    "AD_ENABLE_CODEX",
    "DEBATE_CONTROL_TOKEN",
}


def test_child_gets_only_the_allow_list(cli, monkeypatch, tmp_path):
    # AD_ENABLE_CODEX is already "1" (the fixture) and must not reach the child either.
    for name in (NEVER_PASSED - {"AD_ENABLE_CODEX"}) | LOGIN_NAMES["claude"] | LOGIN_NAMES["codex"]:
        monkeypatch.setenv(name, f"synthetic-{name.lower()}")
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    dump = tmp_path / "child-env.json"
    call, _, _ = cli(
        "#!/usr/bin/env python3\nimport json, os\n"
        f"open({str(dump)!r}, 'w').write(json.dumps(dict(os.environ)))\n"
    )

    call("say something")

    env = json.loads(dump.read_text())
    names = {name.upper() for name in env}  # the host may also hold no_proxy and the like
    other = "codex" if cli.kind == "claude" else "claude"
    assert names <= process.CHILD_ENV[cli.kind] | {"__CF_USER_TEXT_ENCODING"}
    assert not NEVER_PASSED & names
    assert LOGIN_NAMES[cli.kind] <= names
    assert not LOGIN_NAMES[other] & names
    assert env["NO_PROXY"] == "localhost,127.0.0.1"


def test_each_spawn_is_logged_with_its_executable_and_flags_and_never_its_prompt(cli, caplog):
    """I-072: one line per spawn, the record of how a debater was started: the executable and
    its flags. The prompt that rides ``--append-system-prompt`` and a path stay out, also when
    the prompt is shaped like flags."""
    call, provider, _ = cli(
        "#!/usr/bin/env python3\nimport json\n"
        "print(json.dumps({'type': 'result', 'result': 'ok'}))\n"
        "print(json.dumps({'type': 'item.completed',"
        " 'item': {'type': 'agent_message', 'text': 'ok'}}))\n"
    )
    persona = "--verbose PRIVATE_PERSONA --tools Bash"  # shaped like flags: still the prompt

    with caplog.at_level(logging.INFO, logger="agents_debate.providers.process"):
        result = call("PRIVATE_INSTRUCTION", system_prompt=persona)

    assert result.success is True
    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert message.startswith(f"{provider._process.label} spawned with ")
    shown = json.loads(message.split(" spawned with ", 1)[1])
    executable = provider.claude_path if cli.kind == "claude" else provider.codex_path
    assert shown[0] == executable  # as the command line names it, before any lookup on PATH
    if cli.kind == "claude":
        assert shown == [
            executable,
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",
            "--permission-mode",
            "auto",
            "--tools",
            "WebSearch",
            "--strict-mcp-config",
            "--setting-sources",
            "",
            "--allowedTools",
            "WebSearch",
            "--disallowedTools",
            "Bash,Read,Grep,Glob,Write,Edit,NotebookEdit,Task,WebFetch,Skill",
            "--append-system-prompt",
            "<not logged>",
        ]  # one --verbose: the persona's own copy never passed for a flag
    else:
        assert shown == [
            executable,
            "--search",
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "-C",
            "<not logged>",
            "--json",
            "--output-last-message",
            "<not logged>",
        ]
        assert provider._scratch_dir is not None and provider._scratch_dir not in message
    assert "PRIVATE" not in message


def test_a_word_nobody_vouched_for_stays_out_of_the_spawn_line_with_what_follows_it():
    """The table decides what a spawn line shows: a flag added to a command later, and what it
    carries, reaches no log until the table names it; the executable always does."""
    shown = json.loads(process.spawn_line(["cli", "--tools", "", "--new-flag", "PRIVATE", "tail"]))

    assert shown == ["cli", "--tools", ""]
