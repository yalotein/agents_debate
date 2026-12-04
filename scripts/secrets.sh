# shellcheck shell=sh
# scripts/secrets.sh: SOURCE this (do not execute it).
#
#     source scripts/secrets.sh        # bash or zsh
#     . scripts/secrets.sh             # POSIX sh
#
# 1. Refuses a secrets.env that group or others may access (chmod 600 fixes it).
# 2. Exports every KEY=VALUE in <repo-root>/secrets.env (SECRETS_ENV overrides the path).
# 3. Builds AD_DSN, AD_RUNNER_DSN and AD_MIGRATE_DSN as
#    postgresql://<role>:<password>@<AD_PG_ADDR> unless that DSN is already set.
# 4. Warns, by name only, about a [GENERATED] key that is empty or a placeholder.
# On error it returns non-zero; it never exits your shell.

_ad_self="${BASH_SOURCE:-$0}"
case "${_ad_self}" in
    */secrets.sh) _ad_root="$(CDPATH= cd -- "$(dirname -- "${_ad_self}")/.." && pwd)" ;;
    *) _ad_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)" ;;
esac
_ad_file="${SECRETS_ENV:-${_ad_root}/secrets.env}"
_ad_rc=0

if [ ! -f "${_ad_file}" ]; then
    echo "ERROR: ${_ad_file} not found. Create it with ./scripts/gen_secrets.sh, then source this again." >&2
    _ad_rc=1
elif [ "$(ls -ln "${_ad_file}" | cut -c5-10)" != "------" ]; then
    echo "ERROR: ${_ad_file} is open to group or others; run: chmod 600 ${_ad_file}" >&2
    _ad_rc=1
else
    set -a
    # shellcheck disable=SC1090
    . "${_ad_file}"
    set +a

    # Empty, or containing CHANGEME, your-, <, example or placeholder (any case).
    _ad_is_placeholder() {
        [ -z "$1" ] && return 0
        case "$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')" in
            *changeme*|*your-*|*'<'*|*example*|*placeholder*) return 0 ;;
        esac
        return 1
    }

    # $1 = DSN name, $2 = role, $3 = password name. A DSN already set wins.
    _ad_build_dsn() {
        eval "_ad_dsn=\${$1:-}; _ad_pw=\${$3:-}"
        if [ -z "${_ad_dsn}" ] && ! _ad_is_placeholder "${_ad_pw}"; then
            eval "$1=\"postgresql://$2:\${_ad_pw}@\${AD_PG_ADDR:-127.0.0.1:5432/agents_memory}\""
            export "$1"
        fi
    }
    _ad_build_dsn AD_DSN ad_app AD_APP_PASSWORD
    _ad_build_dsn AD_RUNNER_DSN ad_runner AD_RUNNER_PASSWORD
    _ad_build_dsn AD_MIGRATE_DSN ad_migrate AD_MIGRATE_PASSWORD

    _ad_missing=""
    for _ad_v in AD_APP_PASSWORD AD_RUNNER_PASSWORD AD_MIGRATE_PASSWORD AD_SECRET_KEY; do
        eval "_ad_val=\${${_ad_v}:-}"
        _ad_is_placeholder "${_ad_val}" && _ad_missing="${_ad_missing} ${_ad_v}"
    done
    if [ -n "${_ad_missing}" ]; then
        echo "WARNING: still placeholders (run ./scripts/gen_secrets.sh):${_ad_missing}" >&2
    fi
    unset -f _ad_is_placeholder _ad_build_dsn 2>/dev/null
fi

unset _ad_self _ad_root _ad_file _ad_dsn _ad_pw _ad_val _ad_v _ad_missing 2>/dev/null
if [ "${_ad_rc}" = 0 ]; then
    unset _ad_rc; return 0 2>/dev/null || exit 0
fi
unset _ad_rc; return 1 2>/dev/null || exit 1
