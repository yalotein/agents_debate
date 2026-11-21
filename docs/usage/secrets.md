# Secrets and per-host settings

The debate product keeps its secrets the way agents_memory does: one tracked
template, one generator, one loader, and one git-ignored file per host.

| File | Tracked | Job |
| --- | --- | --- |
| [`config/secrets.env.example`](../../config/secrets.env.example) | yes | Every setting, each with a tag and a one-line comment. No real value. |
| [`scripts/gen_secrets.sh`](../../scripts/gen_secrets.sh) | yes | Fills the generated keys. |
| [`scripts/secrets.sh`](../../scripts/secrets.sh) | yes | Sourced: exports the file and builds the three database DSNs. |
| `secrets.env` | no (git-ignored, mode 600) | The one file with real values on a host. `secrets.*.env` and `secrets.env.bak` are ignored too. |

The old modes (the `agents-debate` debate command, the GUI, the Feishu examples)
still read `.env`; see [`ENVIRONMENT.md`](../../ENVIRONMENT.md). `secrets.env` is
for the tenant store and the services that arrive from Wave 4 on.

## Create, fill, load

```bash
./scripts/gen_secrets.sh      # first run copies the template to secrets.env
$EDITOR secrets.env           # fill the [YOU PROVIDE] lines you need
source scripts/secrets.sh     # bash, zsh or sh (`. scripts/secrets.sh`)
```

- `gen_secrets.sh` fills `AD_APP_PASSWORD`, `AD_RUNNER_PASSWORD`,
  `AD_MIGRATE_PASSWORD` (64 hex characters each) and `AD_SECRET_KEY` (a Fernet
  key), only while a value is empty or a placeholder. A re-run backs the file up
  to `secrets.env.bak`, keeps every value you set, and appends a generated key an
  older file lacks. It writes mode 600 and prints names, never values.
  `SECRETS_ENV=<path>` points it (and the loader) at another file.
- `secrets.sh` refuses a file that group or others may open (`chmod 600
  secrets.env` fixes it). It builds `AD_DSN`, `AD_RUNNER_DSN` and
  `AD_MIGRATE_DSN` as `postgresql://<role>:<password>@<AD_PG_ADDR>`; a DSN
  already set in your shell wins. It warns, by name, about a generated key that
  is still a placeholder. On error it returns non-zero and leaves your shell open.
- A value that is empty or contains `CHANGEME`, `your-`, `<`, `example` or
  `placeholder` counts as not set.

## What never goes in this file

- A model API key: debaters and the judge use the login of their own CLI.
- A memory database DSN: memory goes through agents_memory's HTTP front door.
- The database owner DSN `AM_PG_OWNER_DSN`: type it in the shell of the one
  `agents-debate provision` command that needs it.

A personal agents_memory key (`AGENTS_MEMORY_API_KEY`) belongs in your own
shell or `agents-debate auth login`, not in a server's `secrets.env`: the loader
exports every line to whatever starts from that shell.

## Rotate

Database passwords: change the line, run `agents-debate provision` again, then
restart the services. `AD_SECRET_KEY`: set a new key, then register the stored
remote-agent credentials again.

## Gate tier 2

`bash scripts/gate_local.sh --tier 2` makes all of this up per run: it starts a
throwaway Postgres in a container (`rescue-ad-tier2-<pid>`, loopback port 55492
by default, `AD_GATE_PG_PORT` to change), provisions, migrates and serves
agents_memory from its own checkout (`AD_GATE_AM_ROOT`, default
`../agents_memory`, which needs its own `.venv`), runs `gen_secrets.sh` and
`secrets.sh` on a scratch file, runs `agents-debate provision` and `migrate`
once the tenant store exists, runs the tests marked `tier2`, and removes the
container, the platform process and the scratch files on exit. With no
container runtime or no agents_memory checkout it prints `SKIPPED:` with the
missing key name, and the result is `INCOMPLETE`, not `PASS`.
