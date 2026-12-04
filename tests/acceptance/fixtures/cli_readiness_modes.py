#!/usr/bin/env python3
"""Local-only Claude CLI preflight failure modes for W05 browser tests."""

import json
from pathlib import Path
import sys
import time

mode = (Path.home() / ".claude-fixture-mode").read_text().strip()

if sys.argv[1:] == ["--version"]:
    if mode == "version_error":
        print("private-version-probe-detail", file=sys.stderr)
        raise SystemExit(2)
    if mode == "version_timeout":
        time.sleep(6)
    print("2.1.296-test-fixture")
elif len(sys.argv) > 1 and sys.argv[1] == "-p" and sys.stdin.read() == "ok":
    # The readiness probe: one sandboxed `claude -p` call.
    if mode == "logged_out":
        print(json.dumps({"type": "result", "is_error": True, "result": "Not logged in"}))
        print("private-auth-detail", file=sys.stderr)
        raise SystemExit(1)
    if mode == "auth_timeout":
        time.sleep(61)
    print(json.dumps({"type": "result", "is_error": False, "result": "ok"}))
elif len(sys.argv) > 1 and sys.argv[1] == "-p":
    print("unexpected speech invocation", file=sys.stderr)
    raise SystemExit(2)
else:
    raise SystemExit(2)
