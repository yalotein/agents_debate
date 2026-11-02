from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
IGNORE_FILE = ROOT / ".trivyignore.yaml"


def test_trivy_exceptions_are_scoped_justified_and_time_bounded():
    document = yaml.safe_load(IGNORE_FILE.read_text(encoding="utf-8"))
    exceptions = document["vulnerabilities"]

    assert len(exceptions) == 8
    for exception in exceptions:
        assert re.fullmatch(r"CVE-\d{4}-\d+", exception["id"])
        assert exception["purls"]
        assert all(purl.startswith("pkg:deb/debian/") for purl in exception["purls"])

        raw_expiry = exception["expired_at"]
        expiry = date.fromisoformat(raw_expiry) if isinstance(raw_expiry, str) else raw_expiry
        assert expiry > date.today(), f"{exception['id']} exception expired on {expiry}"

        statement = exception["statement"]
        assert "Impact:" in statement
        assert "Mitigation:" in statement
        assert "Recheck by expiry." in statement
