#!/usr/bin/env python3
"""Fail if a tracked file contains a credential-shaped string.

This repository has shipped two real credentials before: a Firecrawl API key
in `.mcp.json` and Feishu app secrets pasted into a deployment guide. Both
passed review because nobody was looking. CI runs this on every push.

Placeholders are not secrets: a value made of one repeated character
(`xxxxxxxx`), or one that lacks the mixed case and digits every real token
has, is ignored. Files whose job is to hold placeholders are skipped.

Usage:
    python3 scripts/scan_secrets.py          # scan tracked files
    python3 scripts/scan_secrets.py --self-test

Exit codes:
    0  clean
    1  a credential-shaped string was found (paths and line numbers on stderr)
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

# Files that exist to carry placeholder values or fabricated fixtures.
SKIP_PATHS = {".env.example", "scripts/scan_secrets.py"}
SKIP_PREFIXES = ("docs/review/",)
SKIP_SUFFIXES = (".lock", ".png", ".jpg", ".mp4", ".pdf")

# name -> (pattern, group holding the candidate value)
PATTERNS = {
    "firecrawl key": re.compile(r"\bfc-([0-9a-f]{24,})\b"),
    "openai/anthropic key": re.compile(r"\bsk-(?:or-|ant-)?([A-Za-z0-9]{24,})\b"),
    "aws access key": re.compile(r"\b(AKIA[0-9A-Z]{16})\b"),
    "github token": re.compile(r"\b(ghp_[A-Za-z0-9]{30,})\b"),
    "assigned secret": re.compile(
        r"(?:SECRET|TOKEN|PASSWORD|API_KEY)[A-Z0-9_]*\s*[=:]\s*[\"']?([A-Za-z0-9/+_-]{16,})"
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
}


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


def scan_text(text: str) -> list[tuple[int, str, str]]:
    """Return (line number, finding name, matched value) for one file."""
    findings = []
    for number, line in enumerate(text.splitlines(), start=1):
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(line):
                value = match.group(1)
                if name == "non-allowlisted endpoint host":
                    if value.strip().lower() not in ALLOWED_HOSTS and not looks_like_placeholder(value):
                        findings.append((number, name, value))
                elif not looks_like_placeholder(value):
                    findings.append((number, name, value))
    return findings


def scan_repo(repo_root: Path) -> list[tuple[str, int, str, str]]:
    findings = []
    for relative in tracked_files(repo_root):
        if should_skip(relative):
            continue
        path = repo_root / relative
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, name, value in scan_text(text):
            findings.append((relative, number, name, value))
    return findings


def self_test() -> None:
    # Fixtures are fabricated, never a value this repo has actually held: a
    # scanner that hardcodes real credentials is the leak it exists to stop.
    # Built at runtime so the literal never appears in the file either.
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
    assert scan_text("MINIMAX_BASE_URL=https://gateway.internal-vpce-08x.io/openai/v1"), (
        "a non-allowlisted endpoint host must be caught"
    )
    for ok in (
        "OPENROUTER_BASE_URL=https://openrouter.ai/api/v1",
        "MINIMAX_BASE_URL=https://your-minimax-endpoint.example/openai/v1",
        'callback = "https://open.feishu.cn/webhook"',
    ):
        assert not scan_text(ok), f"legitimate endpoint flagged: {ok}"

    assert should_skip(".env.example") and should_skip("docs/review/x/report.md")
    assert not should_skip("docs/DEPLOYMENT.md")
    print("scan_secrets.py self-test passed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return 0

    findings = scan_repo(Path(args.root).resolve())
    if not findings:
        print("No credential-shaped strings in tracked files.")
        return 0

    print("Credential-shaped strings found in tracked files:", file=sys.stderr)
    for relative, number, name, value in findings:
        print(f"  {relative}:{number}  {name}  {value[:6]}...<redacted>", file=sys.stderr)
    print(
        "\nRotate the credential at its provider, replace the literal with an "
        "environment reference, then re-run.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
