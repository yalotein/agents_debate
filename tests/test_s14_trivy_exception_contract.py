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

    # The list may be empty (the Alpine base scans clean); every entry that
    # does exist must be scoped, justified and not yet expired.
    assert isinstance(exceptions, list)
    for exception in exceptions:
        assert re.fullmatch(r"CVE-\d{4}-\d+", exception["id"])
        assert exception["purls"]
        assert all(purl.startswith("pkg:apk/alpine/") for purl in exception["purls"])

        raw_expiry = exception["expired_at"]
        expiry = date.fromisoformat(raw_expiry) if isinstance(raw_expiry, str) else raw_expiry
        assert expiry > date.today(), f"{exception['id']} exception expired on {expiry}"

        statement = exception["statement"]
        assert "Impact:" in statement
        assert "Mitigation:" in statement
        assert "Recheck by expiry." in statement


def test_local_container_scan_fails_on_high_and_uses_the_ignore_file():
    script = (ROOT / "scripts" / "scan_container.sh").read_text(encoding="utf-8")

    assert "aquasec/trivy:0.76.0@sha256:" in script
    assert "--severity HIGH,CRITICAL --ignorefile /work/.trivyignore.yaml" in script
    assert "--exit-code 1" in script
