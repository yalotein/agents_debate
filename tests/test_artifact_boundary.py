"""Tests for the release archive member-boundary verifier."""

from __future__ import annotations

import io
import tarfile
import zipfile
from pathlib import Path

from scripts.verify_artifact_boundary import archive_members, validate_members

REQUIRED = {
    "agents_debate/utils/prompt_boundary.py",
    "agents_debate/providers/feishu_message_content.py",
    "agents_debate/locales/en.json",
    "agents_debate/locales/zh.json",
    "agents_debate/migrations/0001_tenant.sql",
}


def test_a_wheel_without_the_locale_files_is_rejected():
    errors = validate_members("agents_debate.whl", REQUIRED - {"agents_debate/locales/zh.json"})
    assert errors == ["missing required member: agents_debate/locales/zh.json"]


def test_valid_wheel_and_sdist_members_meet_the_release_boundary():
    assert validate_members("agents_debate.whl", REQUIRED) == []
    assert validate_members("agents_debate.tar.gz", REQUIRED | {"README.md", "LICENSE"}) == []


def test_test_and_source_checkout_files_are_rejected():
    members = REQUIRED | {
        "tests/test_private.py",
        "tests/acceptance/specs/requirements.md",
        "gui/app.py",
    }
    errors = validate_members("agents_debate.tar.gz", members)
    assert any("tests/test_private.py" in error for error in errors)
    assert any("tests/acceptance/specs/requirements.md" in error for error in errors)
    assert any("gui/app.py" in error for error in errors)


def test_sdist_member_paths_drop_only_the_archive_root(tmp_path: Path):
    sdist = tmp_path / "agents-debate.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        for name in REQUIRED:
            payload = name.encode()
            info = tarfile.TarInfo(f"agents-debate-0.1.0/{name}")
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))

    assert archive_members(str(sdist)) == REQUIRED


def test_wheel_member_paths_are_preserved(tmp_path: Path):
    wheel = tmp_path / "agents-debate.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name in REQUIRED:
            archive.writestr(name, "fixture")

    assert archive_members(str(wheel)) == REQUIRED
