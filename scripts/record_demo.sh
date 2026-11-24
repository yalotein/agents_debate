#!/usr/bin/env bash
# Records one demo video of the web app (docs/assets/demo-video/README.md):
#
#   AD_GATE_PG_PORT=55523 bash scripts/record_demo.sh en docs/assets/demo-video/demo.en.mp4
#
# The first argument is the language of the interface and the captions, en or zh; the second is
# the MP4 to write. The stack is the tier-2 gate's throwaway one (scripts/gate_tier2.sh): a
# Postgres container and the agents_memory platform, both on loopback, removed on exit, Ctrl-C
# included. Besides what that needs (Apple Container or Docker, an agents_memory checkout with
# its .venv), it needs this checkout's .venv with its dev extras, Playwright's Chromium, a built
# web app (`pnpm -C web build`), ffmpeg and ffprobe. Prints "SKIPPED: <key>" and exits 1 when it
# cannot run: a skip is not a pass.
#
# Usage: bash scripts/record_demo.sh <en|zh> <out.mp4>
# Env:   PY (default: this checkout's .venv/bin/python), AD_GATE_AM_ROOT, AD_GATE_PG_PORT, C.
set -euo pipefail

repo_root=$(cd "$(dirname "$0")/.." && pwd)
cd "$repo_root"
PY=${PY:-$repo_root/.venv/bin/python}
logdir="${TMPDIR:-/tmp}"; logdir="${logdir%/}/ad_record_demo"  # setup logs, kept for a failure
mkdir -p "$logdir"

# shellcheck source=gate_tier2.sh disable=SC1091  # followed with `shellcheck -x`
. scripts/gate_tier2.sh

if ! tier2_setup; then
    # shellcheck disable=SC2154  # t2_key and t2_detail are set by tier2_setup
    if [ -n "$t2_key" ]; then echo "SKIPPED: $t2_key ($t2_detail)"; else echo "$t2_detail"; fi
    exit 1
fi
"$PY" scripts/record_demo.py "$@"
