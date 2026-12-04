"""tests/README.md is an index by folder: every test folder and the named checks appear in it."""

from pathlib import Path

TESTS = Path(__file__).resolve().parent


def test_readme_names_every_test_folder_and_the_key_checks():
    text = (TESTS / "README.md").read_text(encoding="utf-8")
    folders = {p.name for p in TESTS.iterdir() if p.is_dir() and not p.name.startswith("__")}
    assert [name for name in sorted(folders) if f"{name}/" not in text] == []
    for name in ("test_file_sizes.py", "claude_debater_read_canary.py", "conftest.py"):
        assert name in text
