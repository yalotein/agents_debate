#!/usr/bin/env python3
"""Fail if a tracked file contains a credential-shaped string.

This repository has shipped two real credentials before: a Firecrawl API key
in `.mcp.json` and Feishu app secrets pasted into a deployment guide. Both
passed review because nobody was looking. The local gate
(scripts/gate_local.sh) runs every mode of this before each push.

Placeholders are not secrets: a value made of one repeated character
(`xxxxxxxx`), or one that lacks the mixed case and digits every real token
has, is ignored. Files whose job is to hold placeholders are skipped.

Usage:
    python3 scripts/scan_secrets.py          # scan tracked files
    python3 scripts/scan_secrets.py --candidate  # include untracked and ignored files
    python3 scripts/scan_secrets.py --history    # scan blobs reachable from local refs
                                                 # (minus the reviewed allow file below)
    python3 scripts/scan_secrets.py --self-test

Exit codes:
    0  clean
    1  a credential-shaped string was found (paths and line numbers on stderr)
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

# Files that exist to carry placeholder values or fabricated fixtures.
SKIP_PATHS = {".env.example", "scripts/scan_secrets.py"}
SKIP_PREFIXES = ("docs/review/",)
SKIP_SUFFIXES = (".lock", ".png", ".jpg", ".mp4", ".pdf")
# Candidate mode includes ignored paths so it can inspect local configuration,
# but dependency/runtime caches are neither release inputs nor useful secret
# scan targets. Walking them makes a single generated dependency blob stall the
# scan for minutes while copying large caches into memory.
SKIP_CANDIDATE_DIRS = {
    ".venv",
    "venv",
    "env",
    "ENV",
    "__pypackages__",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".cache",
    ".tox",
    ".nox",
    ".pixi",
    "build",
    "dist",
}

# name -> (pattern, group holding the candidate value)
PATTERNS = {
    "firecrawl key": re.compile(r"\bfc-([0-9a-f]{24,})\b"),
    "openai/anthropic key": re.compile(r"\bsk-(?:or-|ant-)?([A-Za-z0-9]{24,})\b"),
    "aws access key": re.compile(r"\b(AKIA[0-9A-Z]{16})\b"),
    "github token": re.compile(r"\b(ghp_[A-Za-z0-9]{30,})\b"),
    "assigned secret": re.compile(
        r"(?:[A-Z0-9_]*?(?:SECRET|TOKEN|PASSWORD|API_KEY)(?:_[0-9]+)?)"
        r"\s*[=:]\s*[\"']?([A-Za-z0-9/+_-]{16,})"
    ),
    "dsn password": re.compile(r"postgres(?:ql)?://[^:/\s]+:([^@\s]{8,})@"),
    # Deployment identifiers: URL/endpoint-valued settings checked against an
    # allowlist. A private gateway hostname once shipped as a default here and
    # no key-shaped pattern could see it.
    "non-allowlisted endpoint host": re.compile(
        r"\b(?:[A-Z0-9_]*?(?:BASE_URL|_URL|ENDPOINT|_HOST)\s*[=:]\s*[\"']?https?://([^/\"'\s]+))"
    ),
}

# Hosts a tracked file may legitimately reference.
ALLOWED_HOSTS = {
    "open.feishu.cn",
    "api.openai.com",
    "openrouter.ai",
    "api.anthropic.com",
    "claude.ai",
    "localhost",
    "127.0.0.1",
    "pypi.org",
    "github.com",
    "www.python.org",
    "us3.php.net",
}

MAX_ARTIFACT_MEMBER_BYTES = 100 * 1024 * 1024

# Reviewed `<full blob id> <path>` rows the history scan skips. Only blobs whose
# credentials are rotated (dead) belong here; see docs/issues I-001.
HISTORY_ALLOW_FILE = "config/secrets-history-allow.txt"


def looks_like_placeholder(value: str) -> bool:
    """True when a value is obviously a stand-in rather than a credential."""
    if len(set(value)) <= 2:  # xxxxxxxx, aaaabbbb
        return True
    lowered = value.lower()
    if any(word in lowered for word in ("your", "example", "changeme", "placeholder", "redacted")):
        return True
    if any(lowered.endswith(tld) for tld in (".example", ".local", ".test", ".invalid")):
        return True
    # Real tokens mix cases and digits; a value like `sk-or-your-openrouter-key`
    # or a run of one letter does not.
    classes = sum(
        (
            any(c.islower() for c in value),
            any(c.isupper() for c in value),
            any(c.isdigit() for c in value),
        )
    )
    return classes < 2


def should_skip(path: str) -> bool:
    return path in SKIP_PATHS or path.startswith(SKIP_PREFIXES) or path.endswith(SKIP_SUFFIXES)


def should_skip_candidate(path: str) -> bool:
    """Skip generated environments/caches while retaining ignored config and outputs."""
    parts = Path(path).parts
    return (
        path == ".env.example"
        or path.endswith(SKIP_SUFFIXES)
        or any(part in SKIP_CANDIDATE_DIRS for part in parts[:-1])
    )


def tracked_files(repo_root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit("not a git repository")
    return [line for line in result.stdout.splitlines() if line]


def candidate_files(repo_root: Path) -> list[str]:
    """Return tracked, untracked, and ignored paths for a local freeze probe."""
    command = ["git", "-C", str(repo_root), "ls-files"]
    visible = subprocess.run(
        [*command, "--cached", "--others", "--exclude-standard", "-z"],
        capture_output=True,
        check=False,
    )
    ignored = subprocess.run(
        [*command, "--others", "--ignored", "--exclude-standard", "-z"],
        capture_output=True,
        check=False,
    )
    if visible.returncode != 0 or ignored.returncode != 0:
        raise SystemExit("not a git repository")
    paths = {
        path.decode("utf-8", errors="surrogateescape")
        for output in (visible.stdout, ignored.stdout)
        for path in output.split(b"\0")
        if path
    }
    return sorted(paths)


def history_blobs(repo_root: Path) -> list[tuple[str, str, bytes]]:
    """Read each unique blob reachable from any local Git ref."""
    listing = subprocess.run(
        ["git", "-C", str(repo_root), "rev-list", "--objects", "--all"],
        capture_output=True,
        text=True,
        check=False,
    )
    if listing.returncode != 0:
        raise SystemExit("could not enumerate Git history")

    paths: dict[str, str] = {}
    for line in listing.stdout.splitlines():
        object_id, _, path = line.partition(" ")
        paths.setdefault(object_id, path)
    object_ids = list(paths)
    if not object_ids:
        return []

    batch = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "--batch"],
        input=("\n".join(object_ids) + "\n").encode(),
        capture_output=True,
        check=False,
    )
    if batch.returncode != 0:
        raise SystemExit("could not read Git history objects")

    blobs: list[tuple[str, str, bytes]] = []
    offset = 0
    content = batch.stdout
    for requested_id in object_ids:
        header_end = content.find(b"\n", offset)
        if header_end < 0:
            raise SystemExit("malformed git cat-file output")
        header = content[offset:header_end].split()
        offset = header_end + 1
        if len(header) != 3:
            raise SystemExit("malformed git cat-file header")
        object_id, object_type, raw_size = header
        size = int(raw_size)
        data = content[offset : offset + size]
        if len(data) != size:
            raise SystemExit("truncated git cat-file output")
        offset += size
        if content[offset : offset + 1] != b"\n":
            raise SystemExit("malformed git cat-file record")
        offset += 1
        if object_type == b"blob":
            blobs.append((object_id.decode(), paths[requested_id], data))
    return blobs


def parse_history_allow(text: str) -> set[tuple[str, str]]:
    """Parse allow rows; a malformed row fails closed instead of being ignored."""
    allowed = set()
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        object_id, _, path = line.partition(" ")
        path = path.strip()
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", object_id) or not path:
            raise SystemExit(f"{HISTORY_ALLOW_FILE}:{number}: expected '<full blob id> <path>'")
        allowed.add((object_id, path))
    return allowed


def load_history_allow(repo_root: Path) -> set[tuple[str, str]]:
    path = repo_root / HISTORY_ALLOW_FILE
    return parse_history_allow(path.read_text(encoding="utf-8")) if path.exists() else set()


def scan_text(text: str) -> list[tuple[int, str, str]]:
    """Return (line number, finding name, matched value) for one file."""
    findings = []
    for number, line in enumerate(text.splitlines(), start=1):
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(line):
                value = match.group(1)
                if name == "non-allowlisted endpoint host":
                    try:
                        parsed = urlsplit(f"//{value.strip()}")
                        host = (parsed.hostname or value).lower()
                        has_userinfo = parsed.username is not None or parsed.password is not None
                    except ValueError:
                        host = value.lower()
                        has_userinfo = True
                    if (has_userinfo or host not in ALLOWED_HOSTS) and not looks_like_placeholder(
                        value
                    ):
                        findings.append((number, name, value))
                elif not looks_like_placeholder(value):
                    findings.append((number, name, value))
    return findings


def scan_repo(repo_root: Path, *, candidate: bool = False) -> list[tuple[str, int, str, str]]:
    findings = []
    paths = candidate_files(repo_root) if candidate else tracked_files(repo_root)
    for relative in paths:
        if not candidate and should_skip(relative):
            continue
        if candidate and should_skip_candidate(relative):
            continue
        path = repo_root / relative
        try:
            # Never dereference a candidate symlink: it may point outside the
            # repository. Scan its link text itself so a credential-shaped
            # target is still visible without reading the target file.
            text = os.readlink(path) if path.is_symlink() else path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, name, value in scan_text(text):
            findings.append((relative, number, name, value))
    return findings


def scan_history(repo_root: Path) -> list[tuple[str, str, int, str, str]]:
    findings = []
    allowed = load_history_allow(repo_root)
    for object_id, path, data in history_blobs(repo_root):
        if (object_id, path) in allowed:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for number, name, value in scan_text(text):
            # Older versions contain this fabricated endpoint fixture as a
            # literal, which otherwise self-matches the endpoint detector.
            if (
                path == "scripts/scan_secrets.py"
                and name == "non-allowlisted endpoint host"
                and value == "gateway.internal-vpce-08x.io"
            ):
                continue
            findings.append((object_id, path, number, name, value))
    return findings


def scan_artifacts(paths: list[Path]) -> list[tuple[str, str, int, str, str]]:
    """Scan wheel/sdist archive members without extracting them to disk."""
    findings = []

    def scan_member(archive_path: Path, member_name: str, raw: bytes) -> None:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return
        for number, name, value in scan_text(text):
            findings.append((str(archive_path), member_name, number, name, value))

    for archive_path in paths:
        if zipfile.is_zipfile(archive_path):
            with zipfile.ZipFile(archive_path) as archive:
                for member in archive.infolist():
                    if member.is_dir():
                        continue
                    if member.file_size > MAX_ARTIFACT_MEMBER_BYTES:
                        raise ValueError(f"archive member exceeds scan limit: {member.filename}")
                    with archive.open(member) as stream:
                        raw = stream.read(MAX_ARTIFACT_MEMBER_BYTES + 1)
                    if len(raw) > MAX_ARTIFACT_MEMBER_BYTES:
                        raise ValueError(f"archive member exceeds scan limit: {member.filename}")
                    scan_member(archive_path, member.filename, raw)
            continue

        try:
            archive = tarfile.open(archive_path, mode="r:*")
        except (tarfile.TarError, OSError) as exc:
            raise ValueError(f"unsupported or unreadable artifact: {archive_path.name}") from exc
        with archive:
            for member in archive.getmembers():
                if not member.isfile():
                    continue
                if member.size > MAX_ARTIFACT_MEMBER_BYTES:
                    raise ValueError(f"archive member exceeds scan limit: {member.name}")
                stream = archive.extractfile(member)
                if stream is None:
                    continue
                with stream:
                    raw = stream.read(MAX_ARTIFACT_MEMBER_BYTES + 1)
                if len(raw) > MAX_ARTIFACT_MEMBER_BYTES:
                    raise ValueError(f"archive member exceeds scan limit: {member.name}")
                scan_member(archive_path, member.name, raw)
    return findings


def self_test() -> None:
    # Keep fixtures synthetic and assemble them at runtime. Older scanner
    # history accidentally reused historical credential-shaped values here.
    firecrawl_shaped = "fc-" + "0a1b2c3d4e5f" * 3
    assert scan_text(
        f'FIRECRAWL_API_KEY: "{firecrawl_shaped}"'
    ), "a Firecrawl-shaped key must be caught"

    secret_shaped = "Kq7" + "zR4mWp9xTn2vLb8" * 2
    assert scan_text(f"FEISHU_APP_SECRET_1={secret_shaped}"), "a mixed-case secret must be caught"

    for placeholder in (
        "FEISHU_APP_SECRET_1=xxxxxxxxxxxxxxxxxxxxxxxx",
        "OPENROUTER_API_KEY=sk-or-your-openrouter-key",
        "FEISHU_APP_SECRET_1=<your-app-secret>",
        "AGENTS_MEMORY_DSN=postgresql://am_app:password@localhost:5432/agents_memory",
        'FIRECRAWL_API_KEY: "${FIRECRAWL_API_KEY}"',
    ):
        assert not scan_text(placeholder), f"placeholder flagged: {placeholder}"

    # Endpoint allowlist: a private gateway host must be caught, known vendor
    # hosts and placeholders must pass. Fabricated host, never a real one.
    private_test_host = "gateway." + "internal-vpce-08x.io"
    assert scan_text(
        f"MINIMAX_BASE_URL=https://{private_test_host}/openai/v1"
    ), "a non-allowlisted endpoint host must be caught"
    for ok in (
        "OPENROUTER_BASE_URL=https://openrouter.ai/api/v1",
        "LOCAL_TEST_BASE_URL=http://localhost:1234",
        "LOCAL_TEST_BASE_URL=http://127.0.0.1:8080",
        "MINIMAX_BASE_URL=https://your-minimax-endpoint.example/openai/v1",
        'callback = "https://open.feishu.cn/webhook"',
        "PHP_MANUAL_URL=https://us3.php.net/distributions/manual/php_manual_en.tar.gz",
    ):
        assert not scan_text(ok), f"legitimate endpoint flagged: {ok}"
    assert scan_text("LOCAL_TEST_BASE_URL=http://" + "user:secret" + "@localhost:1234")

    listed = "a" * 40
    assert parse_history_allow(f"# reviewed\n{listed} .mcp.json\n") == {(listed, ".mcp.json")}
    for bad in ("abc123 .mcp.json", f"{listed}"):
        try:
            parse_history_allow(bad)
        except SystemExit:
            pass
        else:
            raise AssertionError(f"malformed allow row accepted: {bad}")

    assert should_skip(".env.example") and should_skip("docs/review/x/report.md")
    assert not should_skip("docs/DEPLOYMENT.md")
    print("scan_secrets.py self-test passed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument(
        "--candidate",
        action="store_true",
        help="also scan untracked and ignored paths (including local config files)",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="scan every blob reachable from local Git refs",
    )
    parser.add_argument(
        "--artifacts",
        nargs="+",
        metavar="ARCHIVE",
        help="scan wheel, zip, or tar source archives without extracting them",
    )
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return 0

    repo_root = Path(args.root).resolve()
    if sum((args.history, args.candidate, args.artifacts is not None)) > 1:
        parser.error("--history, --candidate, and --artifacts are separate scan modes")
    if args.artifacts is not None:
        try:
            artifact_findings = scan_artifacts([Path(path) for path in args.artifacts])
        except (OSError, ValueError) as exc:
            print(f"Artifact scan failed: {exc}", file=sys.stderr)
            return 2
        if not artifact_findings:
            print("No credential-shaped strings in artifacts.")
            return 0
        print("Credential-shaped strings found in artifacts (values suppressed):", file=sys.stderr)
        for artifact, member, number, name, _value in artifact_findings:
            print(f"  {artifact}:{member}:{number}  {name}", file=sys.stderr)
        return 1
    history_findings = scan_history(repo_root) if args.history else []
    findings = [] if args.history else scan_repo(repo_root, candidate=args.candidate)
    scope = (
        "Git history" if args.history else "candidate paths" if args.candidate else "tracked files"
    )
    total_findings = history_findings if args.history else findings
    if not total_findings:
        print(f"No credential-shaped strings in {scope}.")
        return 0

    print(f"Credential-shaped strings found in {scope} (values suppressed):", file=sys.stderr)
    if args.history:
        for object_id, relative, number, name, _value in history_findings:
            print(f"  {object_id} {relative}:{number}  {name}", file=sys.stderr)
    else:
        for relative, number, name, _value in findings:
            print(f"  {relative}:{number}  {name}", file=sys.stderr)
    print(
        "\nRotate the credential at its provider, replace the literal with an "
        "environment reference, then re-run.",
        file=sys.stderr,
    )
    if args.history:
        print(
            f"Once a value is dead, add its '<blob id> <path>' row to {HISTORY_ALLOW_FILE}.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
