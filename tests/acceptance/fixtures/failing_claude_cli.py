#!/usr/bin/env python3
"""Local-only Claude CLI fixture whose speech invocation fails privately."""

import sys

if sys.argv[1:] == ["--version"]:
    print("2.0.0-test-fixture")
elif sys.argv[1:] == ["auth", "status"]:
    print('{"loggedIn":true}')
elif len(sys.argv) > 1 and sys.argv[1] == "-p":
    if sys.stdin.read() == "ok":  # the readiness probe logs in; speeches fail
        print('{"type": "result", "is_error": false, "result": "ok"}')
        raise SystemExit(0)
    print("PRIVATE_CLAUDE_STDERR_CANARY", file=sys.stderr)
    raise SystemExit(23)
else:
    print("unexpected fake CLI invocation", file=sys.stderr)
    raise SystemExit(2)
