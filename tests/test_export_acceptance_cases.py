"""X06-X08 archive edge cases using local filesystem fixtures only."""

import errno
import json
import os
import threading
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from agents_debate.core.state import create_initial_state, create_message
from agents_debate.utils.export import (
    ARCHIVE_SCHEMA_VERSION,
    DebateExporter,
    debate_state_is_aborted,
)


def make_state(topic="archive acceptance"):
    state = create_initial_state(
        topic, [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
    )
    state["messages"] = [create_message("Bot_1", "local archive content", state)]
    return state


def test_aborted_state_classifier_aligns_user_stop_and_speech_failure():
    completed = make_state()
    assert debate_state_is_aborted(completed) is False

    stopped = make_state()
    stopped["termination_status"]["reason"] = "Human requested stop via message gateway"
    assert debate_state_is_aborted(stopped) is True

    failed_speech = make_state()
    failed_speech["messages"][0]["content"] = "(Speech failed; see sanitized diagnostics)"
    assert debate_state_is_aborted(failed_speech) is True


def test_x06_long_unicode_pathlike_topic_keeps_safe_default_archive_name(tmp_path, monkeypatch):
    output_dir = tmp_path / "归档输出"
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(output_dir))
    topic = ("长辩题/../研究\n" * 1200) + "结尾"

    archive_path = Path(DebateExporter.export_to_json(make_state(topic)))
    exported = json.loads(archive_path.read_text(encoding="utf-8"))

    assert archive_path.parent == output_dir
    assert archive_path.name.startswith("debate_") and archive_path.suffix == ".json"
    assert "/" not in archive_path.name and ".." not in archive_path.name
    assert exported["metadata"]["topic"] == topic


def test_full_archive_export_declares_current_schema_version(tmp_path):
    archive_path = Path(
        DebateExporter.export_to_json(make_state(), output_path=str(tmp_path / "v1.json"))
    )
    exported = json.loads(archive_path.read_text(encoding="utf-8"))

    assert ARCHIVE_SCHEMA_VERSION == 1
    assert exported["schema_version"] == ARCHIVE_SCHEMA_VERSION


def test_x07_partial_serialization_failure_preserves_old_archive_and_cleans_temp(
    tmp_path, monkeypatch
):
    import agents_debate.utils.export as export_module

    destination = tmp_path / "existing.json"
    original = '{"metadata":{"topic":"previous"}}'
    destination.write_text(original, encoding="utf-8")

    def write_partial_then_fail(_data, stream, **_kwargs):
        stream.write('{"metadata":{"topic":"incomplete"}')
        stream.flush()
        raise OSError("simulated disk-full after partial serialization")

    monkeypatch.setattr(export_module.json, "dump", write_partial_then_fail)
    with pytest.raises(OSError, match="disk-full"):
        DebateExporter.export_to_json(make_state(), output_path=str(destination))

    assert destination.read_text(encoding="utf-8") == original
    assert json.loads(destination.read_text(encoding="utf-8"))["metadata"]["topic"] == ("previous")
    assert list(tmp_path.iterdir()) == [destination]


def test_x07_messages_export_partial_failure_preserves_old_archive_and_cleans_temp(
    tmp_path, monkeypatch
):
    import agents_debate.utils.export as export_module

    destination = tmp_path / "existing-messages.json"
    original = '[{"content":"previous"}]'
    destination.write_text(original, encoding="utf-8")

    def write_partial_then_fail(_data, stream, **_kwargs):
        stream.write('[{"content":"incomplete"}')
        stream.flush()
        raise OSError("simulated disk-full after partial serialization")

    monkeypatch.setattr(export_module.json, "dump", write_partial_then_fail)
    with pytest.raises(OSError, match="disk-full"):
        DebateExporter.export_messages_only(make_state(), output_path=str(destination))

    assert destination.read_text(encoding="utf-8") == original
    assert json.loads(destination.read_text(encoding="utf-8")) == [{"content": "previous"}]
    assert list(tmp_path.iterdir()) == [destination]


@pytest.mark.parametrize(
    ("failure_point", "error_number"),
    [
        ("chmod", errno.EPERM),
        ("serialize", errno.ENOSPC),
        ("fsync", errno.ENOSPC),
        ("replace", errno.EROFS),
    ],
)
@pytest.mark.parametrize(
    ("writer_name", "writer"),
    [
        ("full", DebateExporter.export_to_json),
        ("messages", DebateExporter.export_messages_only),
    ],
)
def test_d11_storage_failures_preserve_old_archive_and_remove_temporary_files(
    tmp_path, monkeypatch, failure_point, error_number, writer_name, writer
):
    import agents_debate.utils.export as export_module

    destination = tmp_path / f"existing-{writer_name}.json"
    original = (
        '[{"content":"previous"}]'
        if writer_name == "messages"
        else '{"metadata":{"topic":"previous"}}'
    )
    destination.write_text(original, encoding="utf-8")
    failure = OSError(error_number, "simulated output storage failure")

    if failure_point == "chmod":
        monkeypatch.setattr(
            export_module.os, "fchmod", lambda *_args: (_ for _ in ()).throw(failure)
        )
    elif failure_point == "serialize":

        def fail_after_partial_write(_data, stream, **_kwargs):
            stream.write("{")
            raise failure

        monkeypatch.setattr(export_module.json, "dump", fail_after_partial_write)
    elif failure_point == "fsync":
        monkeypatch.setattr(export_module.os, "fsync", lambda _fd: (_ for _ in ()).throw(failure))
    else:
        monkeypatch.setattr(
            export_module.os, "replace", lambda *_args: (_ for _ in ()).throw(failure)
        )

    with pytest.raises(OSError) as caught:
        writer(make_state(), output_path=str(destination))

    assert caught.value.errno == error_number
    assert destination.read_text(encoding="utf-8") == original
    assert list(tmp_path.iterdir()) == [destination]


@pytest.mark.skipif(os.name != "posix", reason="read-only mode bits are POSIX-specific")
def test_d11_actual_read_only_output_directory_preserves_existing_archive(tmp_path):
    destination = tmp_path / "existing.json"
    original = '{"metadata":{"topic":"previous"}}'
    destination.write_text(original, encoding="utf-8")
    tmp_path.chmod(0o555)
    try:
        with pytest.raises(PermissionError):
            DebateExporter.export_to_json(make_state(), output_path=str(destination))
    finally:
        tmp_path.chmod(0o755)

    assert destination.read_text(encoding="utf-8") == original
    assert list(tmp_path.iterdir()) == [destination]


@pytest.mark.skipif(os.name != "posix", reason="RLIMIT_FSIZE is POSIX-specific")
def test_d11_kernel_file_size_limit_preserves_archive_and_cleans_temp(tmp_path):
    """A real RLIMIT_FSIZE write failure must not replace the prior archive."""
    destination = tmp_path / "existing-limited.json"
    original = '{"metadata":{"topic":"previous"}}'
    destination.write_text(original, encoding="utf-8")
    child = r"""
import errno, resource, signal, sys
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.utils.export import DebateExporter

destination = sys.argv[1]
state = create_initial_state(
    "kernel file-size limit", [{"name":"Bot_1", "stance":"support", "role":"Proponent"}], {}
)
state["messages"] = [create_message("Bot_1", "X" * 200000, state)]
resource.setrlimit(resource.RLIMIT_FSIZE, (16384, 16384))
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
try:
    DebateExporter.export_to_json(state, output_path=destination)
except OSError as exc:
    if exc.errno != errno.EFBIG:
        raise
else:
    raise AssertionError("expected the kernel file-size limit to reject the archive write")
"""
    result = subprocess.run(
        [sys.executable, "-c", child, str(destination)],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert destination.read_text(encoding="utf-8") == original
    assert list(tmp_path.iterdir()) == [destination]


@pytest.mark.skipif(os.name != "posix", reason="archive mode bits are POSIX-specific")
@pytest.mark.parametrize(
    "writer",
    [DebateExporter.export_to_json, DebateExporter.export_messages_only],
    ids=["full-archive", "messages-only"],
)
def test_x09_overwriting_permissive_archive_reapplies_owner_only_mode(tmp_path, writer):
    destination = tmp_path / "existing.json"
    destination.write_text("old archive", encoding="utf-8")
    destination.chmod(0o644)

    writer(make_state(), output_path=str(destination))

    assert destination.stat().st_mode & 0o777 == 0o600


def test_x08_concurrent_exports_get_unique_complete_archives(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    state = make_state()
    start = threading.Barrier(12)

    def export_one(_index):
        start.wait(timeout=5)
        return Path(DebateExporter.export_to_json(state))

    with ThreadPoolExecutor(max_workers=12) as pool:
        paths = list(pool.map(export_one, range(12)))

    assert len({path.name for path in paths}) == 12
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["metadata"]["topic"] == "archive acceptance"
        assert data["messages"][0]["content"] == "local archive content"
    assert {path.name for path in tmp_path.glob("*.json")} == {path.name for path in paths}


def test_x10_completed_archive_opens_in_a_fresh_process(tmp_path):
    output_dir = tmp_path / "outputs"
    output_dir.mkdir()
    archive_path = Path(
        DebateExporter.export_to_json(
            make_state(topic="process restart persistence"),
            output_path=str(output_dir / "debate_completed.json"),
        )
    )
    env = os.environ.copy()
    env["AGENTS_DEBATE_OUTPUTS_DIR"] = str(output_dir)
    gui_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    loader = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location('fresh_archive_gui', sys.argv[1])
gui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gui)
result = gui._load_archived_result(sys.argv[2])
assert result['archived'] is True
assert result['status'] == 'completed'
assert result['success'] is True
assert result['summary']['topic'] == 'process restart persistence'
assert result['messages']
"""
    completed = subprocess.run(
        [sys.executable, "-c", loader, str(gui_path), str(archive_path)],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        # Importing the full GUI dependency graph in a new process can exceed
        # 15 seconds on a shared, memory/CPU-pressured host. Keep a finite
        # ceiling while leaving room for normal cold-start variance.
        timeout=30,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr


def test_x12_archive_count_and_storage_growth_are_observable(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    expected_sizes = []

    for index in range(10):
        state = make_state(topic=f"capacity sample {index}")
        state["messages"] = [create_message("Bot_1", "x" * (1024 * (index + 1)), state)]
        archive_path = Path(DebateExporter.export_to_json(state))
        expected_sizes.append(archive_path.stat().st_size)

    archives = list(tmp_path.glob("*.json"))
    measured_bytes = sum(path.stat().st_size for path in archives)
    assert len(archives) == 10
    assert measured_bytes == sum(expected_sizes)
    assert expected_sizes == sorted(expected_sizes)
    assert measured_bytes > 10 * 1024


def test_x13_backup_restore_archive_opens_on_clean_output_root(tmp_path):
    source_outputs = tmp_path / "source-instance" / "outputs"
    source_outputs.mkdir(parents=True)
    archive_path = Path(
        DebateExporter.export_to_json(
            make_state(topic="backup restore acceptance"),
            output_path=str(source_outputs / "debate_completed.json"),
        )
    )
    backup_path = tmp_path / "archives.tar.gz"
    subprocess.run(["tar", "-czf", str(backup_path), "-C", str(source_outputs), "."], check=True)
    restored_outputs = tmp_path / "restored-instance" / "outputs"
    restored_outputs.mkdir(parents=True)
    subprocess.run(
        [
            "tar",
            "-xzf",
            str(backup_path),
            "--no-same-owner",
            "-C",
            str(restored_outputs),
        ],
        check=True,
    )

    env = os.environ.copy()
    env["AGENTS_DEBATE_OUTPUTS_DIR"] = str(restored_outputs)
    gui_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    loader = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location('restored_archive_gui', sys.argv[1])
gui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gui)
result = gui._load_archived_result(sys.argv[2])
assert result['status'] == 'completed'
assert result['summary']['topic'] == 'backup restore acceptance'
assert result['messages'][0]['content'] == 'local archive content'
"""
    restored_path = restored_outputs / archive_path.name
    opened = subprocess.run(
        [sys.executable, "-c", loader, str(gui_path), str(restored_path)],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )

    assert opened.returncode == 0, opened.stderr
