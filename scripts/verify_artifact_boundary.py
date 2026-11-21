#!/usr/bin/env python3
"""Verify release archives contain package sources but not local test data."""

from __future__ import annotations

import argparse
import sys
import tarfile
import zipfile
from pathlib import PurePosixPath

REQUIRED_MEMBERS = {
    "agents_debate/utils/prompt_boundary.py",
    "agents_debate/providers/feishu_message_content.py",
    "agents_debate/locales/en.json",
    "agents_debate/locales/zh.json",
    "agents_debate/migrations/0001_tenant.sql",
}
FORBIDDEN_COMPONENTS = {"tests", ".env", ".venv", "outputs"}
FORBIDDEN_PATHS = {"gui/app.py", "gui/interventions.py"}


def archive_members(artifact: str) -> set[str]:
    """Read normalized paths from a wheel or source distribution."""
    if artifact.endswith(".whl"):
        with zipfile.ZipFile(artifact) as archive:
            return {name.rstrip("/") for name in archive.namelist() if name.rstrip("/")}
    if artifact.endswith((".tar.gz", ".tgz")):
        with tarfile.open(artifact, "r:gz") as archive:
            members = set()
            for entry in archive.getmembers():
                path = PurePosixPath(entry.name)
                if not entry.isdir() and len(path.parts) > 1:
                    members.add(str(PurePosixPath(*path.parts[1:])))
            return members
    raise ValueError(f"unsupported artifact type: {artifact}")


def validate_members(artifact: str, members: set[str]) -> list[str]:
    """Return missing-required and forbidden member diagnostics."""
    errors = [f"missing required member: {name}" for name in sorted(REQUIRED_MEMBERS - members)]
    for member in sorted(members):
        path = PurePosixPath(member)
        if FORBIDDEN_COMPONENTS.intersection(path.parts):
            errors.append(f"forbidden member: {member}")
        if member in FORBIDDEN_PATHS or member.endswith(("/gui/app.py", "/gui/interventions.py")):
            errors.append(f"source-checkout-only GUI member: {member}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", nargs="+", help="wheel and source archive paths")
    args = parser.parse_args()

    types = {"wheel" if path.endswith(".whl") else "sdist" for path in args.artifacts}
    if types != {"wheel", "sdist"}:
        parser.error("provide at least one .whl and one .tar.gz/.tgz artifact")

    failed = False
    for artifact in args.artifacts:
        members = archive_members(artifact)
        errors = validate_members(artifact, members)
        if errors:
            failed = True
            for error in errors:
                print(f"{artifact}: {error}", file=sys.stderr)
        else:
            print(f"{artifact}: boundary clean ({len(members)} members)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
