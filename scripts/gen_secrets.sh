#!/bin/sh
# scripts/gen_secrets.sh: mint strong random values into secrets.env.
#
#     ./scripts/gen_secrets.sh
#
# - First run copies config/secrets.env.example to <repo-root>/secrets.env.
# - Later runs back the file up to secrets.env.bak first.
# - Fills each [GENERATED] key ONLY while its value is still empty or a
#   placeholder, so a re-run never clobbers a value you set. A generated key
#   that an older secrets.env lacks is appended; nothing else changes.
# - Writes mode 0600. Prints variable NAMES only, never a value.
# - SECRETS_ENV points it at another file (the gate and the tests use a scratch one).
# Requires openssl.
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
EXAMPLE="${ROOT}/config/secrets.env.example"
TARGET="${SECRETS_ENV:-${ROOT}/secrets.env}"
umask 077

if ! command -v openssl >/dev/null 2>&1; then
    echo "ERROR: openssl is required but not found." >&2
    exit 1
fi

if [ -f "${TARGET}" ]; then
    cp -f "${TARGET}" "${TARGET}.bak"
    chmod 600 "${TARGET}.bak"
    echo "Backed up existing secrets.env -> secrets.env.bak"
else
    if [ ! -f "${EXAMPLE}" ]; then
        echo "ERROR: ${EXAMPLE} not found; cannot bootstrap secrets.env." >&2
        exit 1
    fi
    cp -f "${EXAMPLE}" "${TARGET}"
    echo "Created secrets.env from config/secrets.env.example"
fi
chmod 600 "${TARGET}"

# Is the current value of $1 empty or a placeholder (CHANGEME, your-, <, example,
# placeholder; case-insensitive)? The same rule as scripts/secrets.sh.
_current_is_placeholder() {
    _val="$(grep -E "^$1=" "${TARGET}" | head -n 1)"
    _val="${_val#*=}"
    [ -z "${_val}" ] && return 0
    case "$(printf '%s' "${_val}" | tr '[:upper:]' '[:lower:]')" in
        *changeme*|*your-*|*'<'*|*example*|*placeholder*) return 0 ;;
    esac
    return 1
}

# Replace the value of $1 with $2 without echoing it. Hex and base64url never hold '|'.
_set_var() {
    _tmp="${TARGET}.sed.$$"
    sed -e "s|^$1=.*\$|$1=$2|" "${TARGET}" > "${_tmp}"
    mv -f "${_tmp}" "${TARGET}"
}

SET_LIST=""
SKIP_LIST=""
_maybe_set() {
    if ! grep -q "^$1=" "${TARGET}"; then
        printf '\n%s=%s\n' "$1" "$2" >> "${TARGET}"
        SET_LIST="${SET_LIST} $1"
    elif _current_is_placeholder "$1"; then
        _set_var "$1" "$2"
        SET_LIST="${SET_LIST} $1"
    else
        SKIP_LIST="${SKIP_LIST} $1"
    fi
}

# 64 hex characters: no escaping needed inside a DSN.
for _k in AD_APP_PASSWORD AD_RUNNER_PASSWORD AD_MIGRATE_PASSWORD; do
    _maybe_set "${_k}" "$(openssl rand -hex 32)"
done
# A Fernet key is the url-safe base64 of 32 random bytes.
_maybe_set AD_SECRET_KEY "$(openssl rand -base64 32 | tr '+/' '-_')"
chmod 600 "${TARGET}"

echo ""
echo "Secrets written into secrets.env (values not shown):"
for _v in ${SET_LIST}; do echo "  + ${_v}"; done
[ -z "${SET_LIST}" ] && echo "  (none: all were already set)"
for _v in ${SKIP_LIST}; do echo "  . ${_v} (already set)"; done
echo ""
echo "Next:"
echo "  1. Fill the [YOU PROVIDE] lines you need in secrets.env."
echo "  2. source scripts/secrets.sh   # exports the file and builds the three DSNs"
