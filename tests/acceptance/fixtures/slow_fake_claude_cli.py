#!/usr/bin/env python3
"""Local-only delayed Claude CLI for exercising live browser controls."""

import json
import sys
import time

if sys.argv[1:] == ["--version"]:
    print("2.0.0-test-fixture")
elif sys.argv[1:] == ["auth", "status"]:
    print('{"loggedIn":true}')
elif len(sys.argv) > 1 and sys.argv[1] == "-p":
    prompt = sys.stdin.read()
    time.sleep(2)
    if "Please address the cost estimate." in prompt:
        result = (
            "[POSITION] I address the cost estimate directly. "
            "[ARGUMENT] The requested cost estimate is relevant. "
            "[EVIDENCE] This targeted response came from the local fixture."
        )
    else:
        result = (
            "[POSITION] I support this option. "
            "[ARGUMENT] It is a useful first step. "
            "[EVIDENCE] This is a delayed local test fixture."
        )
    print(
        json.dumps(
            {
                "type": "result",
                "result": result,
                "num_turns": 1,
            }
        )
    )
else:
    print("unexpected fake CLI invocation", file=sys.stderr)
    raise SystemExit(2)
