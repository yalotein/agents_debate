# shellcheck shell=bash
# Gate tier 2 (real Postgres and agents_memory platform); sourced by gate_local.sh.
# The shape copies agents_memory's scripts/gate_local.sh setup_db. agents_debate
# never imports agents_memory Python: AM runs from its own checkout and venv.
# Every password is generated for this run; nothing outlives it.

C=${C:-$(command -v container || echo "$HOME/.codex/apple-container/Payload/bin/container")}
t2_key="" t2_detail="" t2_dir="" t2_pg="" t2_am_pid=""

tier2_teardown() {
    [ -n "$t2_am_pid" ] && kill "$t2_am_pid" 2>/dev/null
    [ -n "$t2_pg" ] && { "$C" stop "$t2_pg"; "$C" rm "$t2_pg"; } >/dev/null 2>&1
    [ -n "$t2_dir" ] && rm -rf "$t2_dir"
}

# Run agents_memory with only the settings named here: none of the caller's keys
# reach it, and it never falls back to a secrets.env of its own checkout.
am_env() {
    env -i PATH="$PATH" HOME="$HOME" LANG="${LANG:-C.UTF-8}" AGENTS_MEMORY_DSN="$t2_app" \
        AGENTS_MEMORY_MIGRATE_DSN="$t2_mig" AGENTS_MEMORY_MAINT_DSN="$t2_mnt" "$@"
}

wait_for() {
    for _ in $(seq 60); do "$@" >/dev/null 2>&1 && return 0; sleep 1; done
    return 1
}

# True when another process holds the loopback port ``$1`` as a server: a listener, or a socket
# bound for one. It is the bind the container runtime makes for a published port, made as it
# makes it (SO_REUSEADDR: a connection's end, open or closing, does not refuse it). The asked-for
# port is in the range the system hands every process (49152-65535 on macOS), so a server the
# system gave it holds it.
port_held() {
    local rc=0
    "$PY" -c 'import errno, socket, sys
s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind(("127.0.0.1", int(sys.argv[1])))
except OSError as error:
    sys.exit(3 if error.errno == errno.EADDRINUSE else 1)' "$1" 2>/dev/null || rc=$?
    [ $rc = 3 ]
}

# Prints a loopback port the system picks.
free_port() {
    "$PY" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])'
}

# Sets t2_key (a SKIPPED key name) or only t2_detail (a failure) and returns 1.
tier2_setup() {
    local am_root=${AD_GATE_AM_ROOT:-$repo_root/../agents_memory} port=${AD_GATE_PG_PORT:-55492}
    local am_py su mg ap mn base owner am_port
    am_py=$am_root/.venv/bin/python
    if [ ! -f "$am_root/agents_memory/platform/app.py" ] || [ ! -x "$am_py" ]; then
        t2_key=AD_GATE_AM_ROOT t2_detail="no agents_memory checkout with a .venv at $am_root"
        return 1
    fi
    if ! command -v "$C" >/dev/null 2>&1; then
        t2_key=C t2_detail="no container runtime (C=$C)"
        return 1
    fi
    t2_dir=$(mktemp -d) || { t2_detail="mktemp failed"; return 1; }
    trap tier2_teardown EXIT
    trap 'exit 130' INT TERM
    su=$(openssl rand -hex 16) mg=$(openssl rand -hex 16) ap=$(openssl rand -hex 16) mn=$(openssl rand -hex 16)

    "$C" system start >/dev/null 2>&1  # Apple Container only; harmless elsewhere
    t2_pg="rescue-ad-tier2-$$"
    local held started=""
    for _ in 1 2 3; do
        if port_held "$port"; then  # another process holds it: one the system picks, and the run says so
            held=$port
            port=$(free_port) || { t2_detail="no loopback port left for $t2_pg"; return 1; }
            echo "127.0.0.1:$held is in use by another process; the stack's Postgres is on 127.0.0.1:$port instead"
        fi
        "$C" run -d --name "$t2_pg" -e POSTGRES_USER=gate_su -e POSTGRES_PASSWORD="$su" \
            -e POSTGRES_DB=agents_memory_qa -p "127.0.0.1:$port:5432" postgres:16 \
            >/dev/null 2>"$logdir/tier2-pg.log" && { started=1; break; }
        "$C" rm -f "$t2_pg" >/dev/null 2>&1  # what a runtime keeps of a container it could not start
        port_held "$port" || break  # nothing holds it now: the start failed for another reason
    done
    if [ -z "$started" ]; then
        t2_detail="could not start $t2_pg on 127.0.0.1:$port (see $logdir/tier2-pg.log)"; return 1
    fi
    base="127.0.0.1:$port/agents_memory_qa"  # the port Postgres was published on, not always the one asked for
    owner="postgresql://gate_su:$su@$base"
    t2_app="postgresql://am_app:$ap@$base"
    t2_mig="postgresql://am_migrate:$mg@$base"
    t2_mnt="postgresql://am_maint:$mn@$base"
    wait_for "$am_py" -c 'import psycopg, sys; psycopg.connect(sys.argv[1], connect_timeout=2).close()' \
        "$owner" || { t2_detail="$t2_pg not ready after 60 s"; return 1; }

    if ! (cd "$am_root" &&
        am_env AM_PG_OWNER_DSN="$owner" AM_APP_PASSWORD="$ap" AM_MIGRATE_PASSWORD="$mg" \
            AM_MAINT_PASSWORD="$mn" "$am_py" -m agents_memory.memory.provision --database agents_memory_qa &&
        am_env "$am_py" -m agents_memory.memory.migrate) >"$logdir/tier2-am-setup.log" 2>&1; then
        t2_detail="agents_memory provision or migrate failed (see $logdir/tier2-am-setup.log)"; return 1
    fi

    am_port=$(free_port)
    (cd "$am_root" && exec env -i PATH="$PATH" HOME="$HOME" LANG="${LANG:-C.UTF-8}" \
        AGENTS_MEMORY_DSN="$t2_app" AGENT_HOST=127.0.0.1 AGENT_PORT="$am_port" \
        "$am_py" -m agents_memory.platform) >"$logdir/tier2-am-platform.log" 2>&1 &
    t2_am_pid=$!
    wait_for curl -fsS "http://127.0.0.1:$am_port/ready" ||
        { t2_detail="agents_memory platform not ready (see $logdir/tier2-am-platform.log)"; return 1; }

    # AD's own settings come the way an operator gets them: gen_secrets.sh, then secrets.sh.
    SECRETS_ENV="$t2_dir/secrets.env" sh scripts/gen_secrets.sh >/dev/null &&
        printf 'AD_PG_ADDR=%s\nAD_PLATFORM_URL=%s\n' "$base" "http://127.0.0.1:$am_port" \
            >>"$t2_dir/secrets.env" &&
        SECRETS_ENV="$t2_dir/secrets.env" . scripts/secrets.sh ||
        { t2_detail="gen_secrets.sh or secrets.sh failed"; return 1; }
    # AD_GATE_AM_ROOT: the identity tests make accounts with AM's own operator command.
    export AGENTS_MEMORY_TEST_QA_DSN="$t2_app" AGENTS_MEMORY_TEST_OWNER_DSN="$owner" AD_GATE_AM_ROOT="$am_root"

    # The tenant store lands in plan row 4.1; from then on the gate runs it.
    if [ -d agents_debate/migrations ]; then
        if ! { AM_PG_OWNER_DSN="$owner" "$PY" -m agents_debate provision &&
            "$PY" -m agents_debate migrate; } >"$logdir/tier2-ad-setup.log" 2>&1; then
            t2_detail="agents-debate provision or migrate failed (see $logdir/tier2-ad-setup.log)"; return 1
        fi
    fi
}

# The tests marked tier2 (under the given paths; default tests). A skipped tier-2 test fails
# the step: a skip is not a pass.
tier2_tests() {
    local out="$t2_dir/pytest.out" rc
    "$PY" -m pytest -q -p no:cacheprovider -rs -m tier2 "${@:-tests}" >"$out" 2>&1
    rc=$?
    cat "$out"
    [ $rc = 0 ] || return $rc
    if tail -n 1 "$out" | grep -q skipped; then
        echo "a tier-2 test was skipped; a skip is not a pass"
        return 1
    fi
}
