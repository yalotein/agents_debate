"""Exercise archive behavior on an actual bounded tmpfs mount."""

from __future__ import annotations

import errno
import json
import os
from pathlib import Path

from agents_debate.core.state import create_initial_state
from agents_debate.utils.export import DebateExporter


def main() -> int:
    mount = Path("/probe")
    output = Path(os.environ["AGENTS_DEBATE_OUTPUTS_DIR"])
    output.mkdir(parents=True, exist_ok=True)
    fill_path = mount / "capacity-fill.bin"
    block = b"x" * (64 * 1024)

    with fill_path.open("wb") as fill:
        while True:
            stats = os.statvfs(mount)
            total = stats.f_blocks * stats.f_frsize
            free = stats.f_bavail * stats.f_frsize
            if total and free / total <= 0.10:
                break
            fill.write(block)
            fill.flush()

        near_full_percent = round(100 * (1 - free / total), 2)
        full_errno = None
        while True:
            try:
                fill.write(block)
                fill.flush()
            except OSError as exc:
                full_errno = exc.errno
                break

    state = create_initial_state(
        "synthetic capacity probe",
        [{"name": "Probe", "stance": "neutral", "role": "fixture"}],
        {},
    )
    export_errno = None
    try:
        DebateExporter.export_to_json(state)
    except OSError as exc:
        export_errno = exc.errno

    output_files = list(output.iterdir())
    report = {
        "tmpfs_total_bytes": total,
        "near_full_percent": near_full_percent,
        "fill_errno_is_enospc": full_errno == errno.ENOSPC,
        "archive_errno_is_enospc": export_errno == errno.ENOSPC,
        "archive_or_temp_files_left": len(output_files),
    }
    print(json.dumps(report, sort_keys=True))
    return (
        0
        if (
            report["fill_errno_is_enospc"]
            and report["archive_errno_is_enospc"]
            and report["archive_or_temp_files_left"] == 0
        )
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
