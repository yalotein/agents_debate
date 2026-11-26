#!/usr/bin/env bash
cd "$(dirname "$0")/.."
# The live proof of goal conditions 4 and 5 (docs/usage/live-proof.md): the throwaway stack of
# gate tier 2 (scripts/gate_tier2.sh: a Postgres container, agents_memory served from its own
# checkout, agents_debate provisioned), then scripts/live_proof.py. The stack is removed on exit.
#
# Usage: AD_GATE_PG_PORT=55543 bash scripts/live_proof.sh
# Env:   AD_GATE_AM_ROOT (the agents_memory checkout; default ../agents_memory), AD_GATE_PG_PORT
#        (default 55492), AD_LIVE_PROOF_OUT (the evidence bundle's folder; default: a new
#        /tmp/agents-debate-live-proof/run.*), PY (default: this checkout's .venv/bin/python), C (container
#        runtime).
# Exit:  the proof's own. 0 every clause true; 1 a clause this host could have proven is false,
#        or the run broke; 2 a tool is missing; 3 the run came to its end with the local Claude
#        Code seat left out for the owner's missing debater login.
# The stack prints "SKIPPED: <key name>" and exits 1 when it cannot be set up.
set -uo pipefail

repo_root="$PWD"
PY=${PY:-$repo_root/.venv/bin/python}
logdir="${TMPDIR:-/tmp}"; logdir="${logdir%/}/ad_live_proof"  # the stack's logs, kept for a failure
mkdir -p "$logdir" || exit 1

. scripts/gate_tier2.sh

if ! tier2_setup; then
    if [ -n "${t2_key:-}" ]; then echo "SKIPPED: $t2_key ($t2_detail)"; else echo "$t2_detail"; fi
    exit 1
fi
"$PY" scripts/live_proof.py
exit $?
