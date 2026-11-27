# Secrets and per-host settings

The debate product keeps its secrets the way agents_memory does: one tracked
template, one generator, one loader, and one git-ignored file per host.

| File | Tracked | Job |
| --- | --- | --- |
| [`config/secrets.env.example`](../../config/secrets.env.example) | yes | Every setting, each with a tag and a one-line comment. No real value. |
| [`scripts/gen_secrets.sh`](../../scripts/gen_secrets.sh) | yes | Fills the generated keys. |
| [`scripts/secrets.sh`](../../scripts/secrets.sh) | yes | Sourced: exports the file and builds the three database DSNs. |
| `secrets.env` | no (git-ignored, mode 600) | The one file with real values on a host. `secrets.*.env` and `secrets.env.bak` are ignored too. |

The Python examples still read `.env`; see
[`ENVIRONMENT.md`](../../ENVIRONMENT.md). `secrets.env` is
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
- `agents-debate runner` checks its store before it starts and refuses in one
  line that names the cause when the database cannot be reached, schema
  `agents_debate` is missing from it, or the role in `AD_RUNNER_DSN` may not use
  that schema: `AD_RUNNER_DSN` must be the runner's own role, `ad_runner`, which
  the first migration grants its use.

## What never goes in this file

- A model API key: debaters and the judge use the login of their own CLI.
- A memory database DSN: memory goes through agents_memory's HTTP front door.
- The database owner DSN `AM_PG_OWNER_DSN`: type it in the shell of the one
  `agents-debate provision` command that needs it.

And none of the database passwords or DSNs (`AD_*_PASSWORD`, `AD_DSN`,
`AD_RUNNER_DSN`, `AD_MIGRATE_DSN`) ever goes to a user: whoever holds `AD_DSN`
can act as any user in any workspace, because the workspace check runs in the
API, not in the database role.

A personal agents_memory key (`AGENTS_MEMORY_API_KEY`) belongs in your own
shell or `agents-debate auth login`, not in a server's `secrets.env`: the loader
exports every line to whatever starts from that shell.

A headless Claude Code CLI login for a container or systemd runner
(`CLAUDE_CODE_OAUTH_TOKEN`, or `ANTHROPIC_AUTH_TOKEN` with `ANTHROPIC_BASE_URL`,
or `CLAUDE_CONFIG_DIR`; ruling F18) belongs in the runner's own mode-600
environment file or shell, never in the API's `secrets.env` or baked into a
container image; see [DEPLOYMENT.md](../DEPLOYMENT.md#docker).

## Provision and migrate the tenant store

Debates live in schema `agents_debate` inside agents_memory's database, behind
row-level security. Run once per database, after agents_memory's own migrate
(it needs migration 0022), with `secrets.sh` sourced:

```bash
AM_PG_OWNER_DSN='postgresql://<owner>:<password>@<host>:5432/agents_memory' \
    agents-debate provision     # or leave it unset and type it at the prompt
agents-debate migrate           # runs as ad_migrate through AD_MIGRATE_DSN
```

- `provision` creates or updates roles `ad_migrate`, `ad_app` and `ad_runner`
  (passwords from the three `AD_*_PASSWORD` lines, sent as SCRAM verifiers),
  sets the limits of `ad_app` (20 connections, statement 5 s, lock 2 s, idle in
  transaction 10 s) and `ad_runner` (10, 10 s, 2 s, 15 s), creates the schema
  owned by `ad_migrate`, and grants `ad_migrate` alone the right to call
  `agents_memory.am_member_role`. The owner DSN names the agents_memory
  database, must be a superuser (or a role that may act as the three roles),
  and is never stored.
- `migrate` applies `agents_debate/migrations/*.sql` in one transaction and
  refuses any role that does not own the schema. Only what `schema_migrations`
  has not recorded is applied, so a re-run changes nothing: run it again after
  an upgrade, before the new build starts (the runner asks the store at every
  look whether a human seat's holder is still a member, migration 0008).
  Rollback files sit in `migrations/rollback/` and are run by hand.

## Import old archives

Debates run before the tenant store exist only as JSON archives
(`outputs/debate_*.json`, or `outputs/users/<principal>/` with the trusted
proxy). Load them as ended debates so every face lists them:

```bash
agents-debate --workspace team_<hex> import-archive outputs/   # a folder or one file
```

- `import-archive` is an operator command, run on the API host with
  `secrets.sh` sourced: it writes to the database directly through `AD_DSN`
  (and asks `AD_PLATFORM_URL` who the credential belongs to). Never hand
  `AD_DSN` to a user so they can import: see "What never goes" above.
- The debates are filed under whoever holds the credential (`--api-key-stdin`,
  `AGENTS_MEMORY_API_KEY` or the saved `auth login` session); it must be a
  member of the workspace and becomes the host of what it imports.
- A folder is read one level deep, never recursively, so workspaces do not
  mix: import each `outputs/users/<principal>/` folder on its own, into that
  person's workspace. A path with no `debate_*.json` exits 3.
- Status maps `completed` to `completed`, `aborted` to `stopped`, `error` to
  `failed`. Each speech is stored as a `speech.imported` event. A seat whose
  provider no longer exists (the old direct-API stack) becomes `claude_code`;
  it never runs again, and the archive's provider name is kept in the seat as
  `imported_provider`, which the web app's history shows.
- The same file imported again into the same workspace, by anyone, is the same
  debate. A file that is not a readable archive is skipped and named; the exit
  code is then 3. `--json` prints the report.

## Rotate

Database passwords: change the line, run `agents-debate provision` again, then
restart the services. `AD_SECRET_KEY`: set a new key, then register the stored
remote-agent credentials again.

## Gate tier 2

`bash scripts/gate_local.sh --tier 2` makes all of this up per run: it starts a
throwaway Postgres in a container (`rescue-ad-tier2-<pid>`, loopback port 55492
by default, `AD_GATE_PG_PORT` to change; a port another process holds as a
server is replaced by one the system picks, and the run prints it), provisions,
migrates and serves agents_memory from its own checkout (`AD_GATE_AM_ROOT`, default
`../agents_memory`, which needs its own `.venv`), runs `gen_secrets.sh` and
`secrets.sh` on a scratch file, runs `agents-debate provision` and `migrate`
once the tenant store exists, runs the tests marked `tier2`, and removes the
container, the platform process and the scratch files on exit. With no
container runtime or no agents_memory checkout it prints `SKIPPED:` with the
missing key name, and the result is `INCOMPLETE`, not `PASS`. The memory contract test
(`tests/contract/test_memory_front_door.py`) is one of those tier-2 tests; agents_memory's own
gate runs it as well, through `scripts/gate_contract.sh`, which does the same setup and runs
only that file.
