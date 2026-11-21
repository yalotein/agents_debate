#!/usr/bin/env bash
# The local gate, tier 1 (no services). This repo has no CI (owner ruling F12):
# this script is the gate and runs what .github/workflows/ci.yml ran. Every step
# runs even after an earlier one fails, logs to its own file, and the run ends
# with a summary block. A step whose tool is missing prints "SKIPPED: <step>";
# a skipped step is not a pass, so the result is then INCOMPLETE, not PASS.
#
# Usage: bash scripts/gate_local.sh
# Env:   PY (default: .venv/bin/python, else python on PATH).
# Tools: pytest ruff black mypy (the dev extra), pip-audit and build
#        (pip install pip-audit build), Docker for the container audit, and
#        network access for the audit and the wheel install.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$here/.." && pwd)"
cd "$repo_root" || exit 1

STEPS="tests ruff black mypy secrets-self-test secrets-tracked secrets-history"
STEPS="$STEPS dependency-audit container-audit wheel"
ALLOW_FILE=config/secrets-history-allow.txt

if [ -z "${PY:-}" ]; then
    PY=$repo_root/.venv/bin/python
    [ -x "$PY" ] || PY=python
fi

commit=$(git rev-parse HEAD 2>/dev/null) || commit=none
dirty=no
[ -n "$(git status --porcelain 2>/dev/null)" ] && dirty=yes
logdir="${TMPDIR:-/tmp}"; logdir="${logdir%/}/ad_gate_local.${commit:0:12}"
mkdir -p "$logdir" || exit 1

# Results live in res_<step> / det_<step> (bash 3.2 has no associative arrays).
key() { echo "${1//-/_}"; }
set_res() { printf -v "res_$(key "$1")" '%s' "$2"; printf -v "det_$(key "$1")" '%s' "$3"; }
has_mod() { "$PY" -c "import $1" >/dev/null 2>&1; }

run() {
    local step=$1 log="$logdir/$1.log"
    shift
    echo "==> $step"
    if "$@" 2>&1 | tee "$log"; then
        set_res "$step" PASS "$(tail -n 1 "$log")"
    else
        set_res "$step" FAIL "$(tail -n 1 "$log")"
    fi
}

skip() {
    echo "SKIPPED: $1 ($2)"
    set_res "$1" SKIPPED "$2"
}

# Build both release archives, scan them, check the file boundary, then install
# the wheel with the server extra in a fresh venv and import the entry modules.
wheel_check() {
    local d rc
    d=$(mktemp -d) || return 1
    (
        "$PY" -m build --outdir "$d/dist" . &&
        "$PY" scripts/scan_secrets.py --artifacts "$d"/dist/*.whl "$d"/dist/*.tar.gz &&
        "$PY" scripts/verify_artifact_boundary.py "$d"/dist/*.whl "$d"/dist/*.tar.gz &&
        "$PY" -m venv "$d/venv" &&
        "$d/venv/bin/python" -m pip install -q "$(ls "$d"/dist/*.whl)[server]" &&
        cd "$d" &&
        "$d/venv/bin/python" -c "
import agents_debate
import agents_debate.core.config
import agents_debate.engine.moderator
import agents_debate.providers.claude_code_provider
from agents_debate.server import webhook_server
assert webhook_server.FASTAPI_AVAILABLE, 'server extra did not deliver fastapi'
from agents_debate import AgentConfig, DebateConfig, TerminationConfig, MemoryConfig
role = DebateConfig(topic='t', language='zh', agents=[AgentConfig()]).agents[0].role
assert role != 'prompt.default_role', 'the wheel did not ship the locale files'
print('wheel imports cleanly:', agents_debate.__version__)
"
    )
    rc=$?
    rm -rf "$d"
    return $rc
}

for step in $STEPS; do
    case "$step" in
        tests)
            if has_mod pytest; then run tests "$PY" -m pytest -q -p no:cacheprovider tests
            else skip tests "pytest not installed"; fi ;;
        ruff)
            if has_mod ruff; then run ruff "$PY" -m ruff check agents_debate/ gui/ tests/ examples/
            else skip ruff "ruff not installed"; fi ;;
        black)
            if has_mod black; then run black "$PY" -m black --check agents_debate/ gui/ tests/ examples/
            else skip black "black not installed"; fi ;;
        mypy)
            if has_mod mypy; then run mypy "$PY" -m mypy agents_debate/
            else skip mypy "mypy not installed"; fi ;;
        secrets-self-test) run "$step" "$PY" scripts/scan_secrets.py --self-test ;;
        # Tracked files are what a push sends (CI scanned a clean checkout).
        # --candidate also reads the ignored .env, so it stays a release-freeze
        # tool; in the hook it failed every push on a working checkout.
        secrets-tracked) run "$step" "$PY" scripts/scan_secrets.py ;;
        secrets-history)
            run "$step" "$PY" scripts/scan_secrets.py --history
            [ "$res_secrets_history" = FAIL ] && set_res "$step" FAIL \
                "Git history holds credential blobs not listed in $ALLOW_FILE; expected until the owner rotates them (I-001, plan row 0.1)" ;;
        dependency-audit)
            if has_mod pip_audit; then run "$step" "$PY" -m pip_audit --skip-editable
            else skip "$step" "pip-audit not installed"; fi ;;
        container-audit)
            if docker info >/dev/null 2>&1; then run "$step" bash scripts/scan_container.sh
            else skip "$step" "docker not running"; fi ;;
        wheel)
            if has_mod build; then run wheel wheel_check
            else skip wheel "build not installed"; fi ;;
    esac
done

result=PASS
echo "== gate_local summary =="
echo "commit: $commit dirty=$dirty"
echo "tier: 1 (no services)"
for step in $STEPS; do
    r_var="res_$(key "$step")"; d_var="det_$(key "$step")"
    case "${!r_var}" in
        FAIL) result=FAIL ;;
        SKIPPED) [ $result = PASS ] && result=INCOMPLETE ;;
    esac
    echo "$step: ${!r_var}${!d_var:+ ${!d_var}}"
done
echo "result: $result"
echo "logs: $logdir"
echo "== end gate_local summary =="
[ $result = PASS ]
