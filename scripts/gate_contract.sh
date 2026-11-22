#!/usr/bin/env bash
# The memory contract test alone (design 12 section 9.9): agents_memory's own gate runs this, so
# the consumer is pinned on both sides. Same setup as gate tier 2 (gate_tier2.sh: a throwaway
# Postgres, agents_memory served from its checkout, AD provisioned), then only
# tests/contract/test_memory_front_door.py. Everything is removed on exit.
#
# Usage: AD_GATE_AM_ROOT=<agents_memory checkout> AD_GATE_PG_PORT=<port> bash scripts/gate_contract.sh
# Env:   PY (default: this checkout's .venv/bin/python), C (container runtime).
# Prints "SKIPPED: <key name>" and exits 1 when it cannot run: a skip is not a pass.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$here/.." && pwd)"
cd "$repo_root" || exit 1
PY=${PY:-$repo_root/.venv/bin/python}
logdir="${TMPDIR:-/tmp}"; logdir="${logdir%/}/ad_gate_contract"  # setup logs, kept for a failure
mkdir -p "$logdir" || exit 1

. "$here/gate_tier2.sh"

if ! tier2_setup; then
    if [ -n "$t2_key" ]; then echo "SKIPPED: $t2_key ($t2_detail)"; else echo "$t2_detail"; fi
    exit 1
fi
tier2_tests tests/contract/test_memory_front_door.py
