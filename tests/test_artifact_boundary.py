"""Tests for the release archive member-boundary verifier."""

from __future__ import annotations

import io
import tarfile
import zipfile
from pathlib import Path

import pytest

from agents_debate.i18n import LOCALES_DIR
from scripts.verify_artifact_boundary import REQUIRED_MEMBERS, archive_members, validate_members

#: The six files of the text catalogue, written out (R1 fixes:ADFIX-6).
CATALOGUE = (
    "agents_debate/locales/en.cli.json",
    "agents_debate/locales/en.json",
    "agents_debate/locales/en.record.json",
    "agents_debate/locales/zh.cli.json",
    "agents_debate/locales/zh.json",
    "agents_debate/locales/zh.record.json",
)
REQUIRED = {
    "agents_debate/utils/prompt_boundary.py",
    "agents_debate/engine/run.py",
    *CATALOGUE,
    "agents_debate/migrations/0001_tenant.sql",
}


@pytest.mark.parametrize("missing", CATALOGUE)
def test_a_wheel_without_one_of_the_catalogue_files_is_rejected(missing):
    """Each file of a language holds its own keys: without any one of them a face has no text."""
    errors = validate_members("agents_debate.whl", REQUIRED - {missing})
    assert errors == [f"missing required member: {missing}"]


def test_every_catalogue_file_of_the_checkout_is_a_required_member():
    """A catalogue file added without the verifier would ship unverified: the verifier's list
    holds every ``locales/*.json`` the package reads."""
    on_disk = {f"agents_debate/locales/{path.name}" for path in LOCALES_DIR.glob("*.json")}
    assert on_disk == set(CATALOGUE)
    assert set(CATALOGUE) <= REQUIRED_MEMBERS


def test_valid_wheel_and_sdist_members_meet_the_release_boundary():
    assert validate_members("agents_debate.whl", REQUIRED) == []
    assert validate_members("agents_debate.tar.gz", REQUIRED | {"README.md", "LICENSE"}) == []


def test_test_files_are_rejected():
    members = REQUIRED | {
        "tests/test_private.py",
        "tests/acceptance/specs/requirements.md",
    }
    errors = validate_members("agents_debate.tar.gz", members)
    assert any("tests/test_private.py" in error for error in errors)
    assert any("tests/acceptance/specs/requirements.md" in error for error in errors)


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
