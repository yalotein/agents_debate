"""Execute the bilingual README Python example exactly as documented."""

import json
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _extract_example(readme_path: Path, marker: str) -> str:
    text = readme_path.read_text(encoding="utf-8")
    assert marker in text
    section = text.split(marker, 1)[1]
    assert "```python" in section
    return section.split("```python", 1)[1].split("```", 1)[0].strip()


def test_bilingual_readme_python_example_runs_unchanged_with_local_provider(tmp_path):
    english = _extract_example(
        ROOT / "README.md", "<summary><b>Headless / programmatic</b></summary>"
    )
    chinese = _extract_example(
        ROOT / "README_zh.md", "<summary><b>无界面运行 / 编程调用</b></summary>"
    )
    assert english == chinese

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    calls_file = tmp_path / "fake-provider-calls.txt"
    fake_cli = fake_bin / "claude"
    fake_cli.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "from pathlib import Path\n"
        "if sys.argv[1:] == ['--version']:\n"
        "    print('2.0.0')\n"
        "elif '-p' in sys.argv and '--append-system-prompt' not in sys.argv:  # readiness probe\n"
        "    print('{\"type\": \"result\", \"result\": \"ok\"}')\n"
        "elif '-p' in sys.argv:\n"
        "    sys.stdin.read()\n"
        f"    calls = Path({str(calls_file)!r})\n"
        "    count = int(calls.read_text()) if calls.exists() else 0\n"
        "    calls.write_text(str(count + 1))\n"
        "    speech = '[POSITION] A four-day week can help when coverage is planned. '\n"
        "    speech += '[ARGUMENT] Staggered schedules can protect service while improving focus. '\n"
        "    speech += '[EVIDENCE] This is a deterministic local test fixture.'\n"
        "    print(json.dumps({'type': 'result', 'result': speech, 'num_turns': 1}))\n"
        "else:\n"
        "    raise SystemExit(3)\n",
        encoding="utf-8",
    )
    fake_cli.chmod(fake_cli.stat().st_mode | stat.S_IXUSR)

    output_dir = tmp_path / "archives"
    environment = {
        "PATH": f"{fake_bin}:/usr/bin",
        "HOME": str(tmp_path),
        "LANG": "C.UTF-8",
        "PYTHONPATH": str(ROOT),
        "PYTHON_DOTENV_DISABLED": "1",
        "AGENTS_DEBATE_OUTPUTS_DIR": str(output_dir),
    }
    result = subprocess.run(
        [sys.executable, "-c", english],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    archives = list(output_dir.glob("*.json"))
    assert len(archives) == 1
    archive = json.loads(archives[0].read_text(encoding="utf-8"))
    assert archive["metadata"]["status"] == "completed"
    assert archive["metadata"]["topic"] == "Should we implement a 4-day work week?"
    participants = {message["agent"] for message in archive["messages"]}
    assert {"HR Expert", "CFO", "Tech Lead", "Judge"} <= participants
    assert calls_file.exists() and int(calls_file.read_text()) > 0


def test_readmes_link_both_current_ui_demos():
    demo_paths = ("docs/assets/demo-video/demo.en.mp4", "docs/assets/demo-video/demo.zh.mp4")
    for filename in ("README.md", "README_zh.md"):
        text = (ROOT / filename).read_text(encoding="utf-8")
        for demo_path in demo_paths:
            assert demo_path in text
        assert "docs/assets/home.png" not in text
        assert "docs/assets/configure.png" not in text
        assert "docs/assets/live-debate.png" not in text
        assert "docs/assets/live-hitl.png" not in text
    for demo_path in demo_paths:
        demo_file = ROOT / demo_path
        assert demo_file.is_file()
        assert demo_file.stat().st_size > 0
