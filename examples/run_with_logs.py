#!/usr/bin/env python3
"""Run the Feishu long-poll example with output captured to a log file."""

import argparse
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def main(argv=None) -> int:
    """Launch the poller as a child without mutating this process's streams."""
    default_log = Path(tempfile.gettempdir()) / (
        f"feishu_debug_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.log"
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--log-file",
        type=Path,
        default=default_log,
        help="append poller output to this file (default: a timestamped file in the temp dir)",
    )
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="authorize Feishu group polling and local log-file creation",
    )
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print(
            "No Feishu polling started and no log created. "
            "Re-run with --confirm-live to authorize group reads."
        )
        return 2

    script = Path(__file__).resolve().with_name("run_longpoll_debug.py")
    args.log_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        with args.log_file.open("a", encoding="utf-8") as log_file:
            result = subprocess.run(
                [sys.executable, str(script), "--confirm-live"],
                stdout=log_file,
                stderr=subprocess.STDOUT,
                check=False,
            )
    except OSError as exc:
        print(f"Could not start monitor or open log: {type(exc).__name__}")
        return 1

    print(f"Monitor exited with status {result.returncode}; log: {args.log_file}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
