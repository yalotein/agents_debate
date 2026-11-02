#!/usr/bin/env python3
"""Deterministic, local-only Claude CLI fixture for install/start smoke tests."""

import json
import sys

if sys.argv[1:] == ["--version"]:
    print("2.0.0-test-fixture")
elif sys.argv[1:] == ["auth", "status"]:
    print('{"loggedIn":true}')
elif len(sys.argv) > 1 and sys.argv[1] == "-p":
    sys.stdin.read()
    print(
        json.dumps(
            {
                "type": "result",
                "result": (
                    "[POSITION] I support this option. "
                    "[ARGUMENT] It is a useful first step. "
                    "[EVIDENCE] This is a local test fixture."
                ),
                "num_turns": 1,
            }
        )
    )
else:
    print("unexpected fake CLI invocation", file=sys.stderr)
    raise SystemExit(2)
