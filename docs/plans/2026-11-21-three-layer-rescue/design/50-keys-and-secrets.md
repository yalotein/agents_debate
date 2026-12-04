# 50. Keys, secrets and logins

- **Status:** proposed, 2026-11-21.
- **Scope:** every key, secret and login the rescue plan needs in AD (agents_debate) and AM (agents_memory), who provides each one, and how AD handles secrets from Wave 4 on.
- **Sources:** the review folder [`../../../review/2026-11-21-three-layer-review/README.md`](../../../review/2026-11-21-three-layer-review/README.md) and the plan [`../2026-11-21-three-layer-rescue.md`](../2026-11-21-three-layer-rescue.md).

- AD copies AM's secrets pattern: one tracked example file, one generator, one loader, one git-ignored `secrets.env` with file mode 600.
- AD holds four secrets of its own (three database passwords and one sealing key). Everything else is a setting, a login, or a key that stays in AM.
- AD holds no model API key and no memory database login. Debaters use the login of their own CLI.
- The owner must do one thing before any push: rotate the leaked Firecrawl key and the Feishu app secrets (D7).
- Gate tiers 1 and 2 run on throwaway values the gate makes itself. Only tier 3 needs a real login.

Words used here. A **DSN** is a database connection string; it holds a password. **SecretStr** is a pydantic field type that prints as `**********` and must be opened on purpose. An **allow-list** names what is permitted; everything else is refused. A **sealing key** encrypts stored credentials. Waves are the ones in the plan (0 to 10). Lines cited as `AD/path:line` or `AM/path:line` were opened and checked on AD `f6d2a8d` and AM `5677bdf`.

## 1. How AM handles secrets today (the pattern to copy)

Nothing to build here. This is the model for section 3.

| Part | Where | What it does |
|---|---|---|
| Tracked example | `AM/config/secrets.env.example` (460 lines, 11 sections) | Lists every variable with a comment. Line 4: "`secrets.env` (git-ignored, mode 0600) is the ONE file that holds every secret and every per-machine setting." |
| Generator | `AM/scripts/gen_secrets.sh` | First run copies the example to `secrets.env` (`:45`). Later runs back the file up to `secrets.env.bak` (`:38`). Fills a value only when it is still a placeholder (`:53-64`). Appends a generated key that an older file lacks (`:85-87`). Prints names, never values (`:138-145`). `SECRETS_ENV` points it at another file for tests (`:29`). |
| Loader | `AM/scripts/secrets.sh` | You `source` it. It exports every line (`:54-57`), derives a few values (`:96-131`), and warns by name about placeholders (`:136-165`). On error it returns non-zero and never closes your shell (`:50`). |
| Placeholder rule | `AM/config/secrets.env.example:36-38` | A value that is empty or contains `CHANGEME`, `your-`, `<`, `example` or `placeholder` counts as "not set". |
| File mode | `AM/scripts/gen_secrets.sh:75`, `AM/scripts/platform_deploy.py:131` | The generator rewrites under `umask 077`; the deploy script runs `chmod 0600`. The loader does not check the mode. |
| Git ignore | `AM/.gitignore:154-157` | `secrets.env`, `secrets.*.env`, `secrets.env.bak` are ignored; the example is kept. |
| Containers | `AM/docs/usage/secrets.md:74-76` | Compose gets `--env-file secrets.env`. Each service lists the variables it needs as `${VAR}`. There is no `env_file:` line, so a service sees only what it lists. |
| Gate scan | `AM/scripts/gate_local.sh:170` | Step `secrets` runs `scripts/security/scan_secrets.py --tracked --fail-on-defaults`. It scans **tracked files only**. |
| History | `AM/docs/usage/secrets.md:239-261` | Old commits still hold dead values. They are found with `--refs HEAD` by hand and covered by a written waiver, not by the gate. |
| User guide | `AM/docs/usage/secrets.md` | One page: create, load, fill, rotate, keep out of git. |

The tag legend, quoted from `AM/config/secrets.env.example:27-34`:

```
#   [GENERATED]     gen_secrets.sh fills it. Do not edit unless rotating.
#   [YOU PROVIDE]   Only you can supply it (provider account, your server).
#   [INIT WRITES]   `python scripts/platform_deploy.py init` appends it.
#   [DEFAULT OK]    A working default is set. Change only if your setup differs.
#   [OPTIONAL]      Leave empty or commented to keep the feature off.
#   [SECRET]        Treat as a credential: never commit, paste, or log it.
#   [NOT SECRET]    Plain configuration, kept here so one file describes a host.
```

AM has seven tags, not four. AD copies `[GENERATED]`, `[YOU PROVIDE]`, `[DEFAULT OK]`, `[OPTIONAL]` and the pair `[SECRET]` / `[NOT SECRET]`. AD does not copy `[INIT WRITES]` (AD has no init step). AM also writes `[AUTO-GENERATED]` on two lines (`:189`, `:194`), a tag its own legend does not list; AD writes `[GENERATED]` only.

Four facts about AM that the plan depends on, all checked:

| Fact | Evidence | What the plan does |
|---|---|---|
| The owner DSN `AM_PG_OWNER_DSN` is **not** in the example file. | Read at `AM/extensions/memory/provision.py:190`. Built for Docker at `AM/deploy/docker-compose.platform.yml:27` from `AM_POSTGRES_PASSWORD`. Shown on a command line in `AM/docs/usage/accounts.md:43`. No hit under `AM/config/`. This corrects the base design, which listed it beside the example's keys. | AD treats it as a one-time value typed by the operator (section 4). AM adds a comment line for it, Wave 2. |
| The rate-limit settings never reach the Docker platform. | `AM/deploy/docker-compose.platform.yml:81` passes `AGENT_TRUSTED_PROXIES` only. `RATE_LIMIT_BURST_SIZE` is read at `AM/extensions/platform/rate_limit_buckets.py:60` and is not in the example. | Wave 2 adds the four `RATE_LIMIT_*` lines to compose (MTO-03, RC-41). |
| The loader exports model keys "for the agents_debate tooling". | `AM/scripts/secrets.sh:96-98` derives `OPENAI_API_KEY`; `:115-131` derive `MODERATOR_LLM_*`; example `:289-295`. | After Wave 3 nothing in AD reads them. AM deletes these lines in Wave 8. Until then see risk 2. |
| Mailed links point at a page only the RAGFlow gateway serves. | `AM/extensions/memory/auth_links.py:77-79` and `AM/extensions/memory/accounts.py:350-353` build `{AM_PUBLIC_URL}/workbench#/...`. This corrects the base design, which said the platform serves that page. | New AM setting `AM_AUTH_LINK_BASE` (B4, section 4). |

Check (exists today): in AM, `python scripts/security/scan_secrets.py --tracked --fail-on-defaults` exits 0 (measured in R2).

## 2. How AD handles secrets today, and what is wrong

| Today | Where | What is wrong | Closes | Fixed in |
|---|---|---|---|---|
| One `.env.example`, copied by hand to `.env`. No generator, no loader, no file mode rule. | `AD/.env.example` (109 lines), `AD/docs/DEPLOYMENT.md:50` | Nothing makes strong values. Nothing checks who can read the file. | RC-28 | Wave 4 |
| Only the CLI loads `.env`. The GUI reads the process environment. | `AD/agents_debate/cli.py:406`, `AD/gui/app.py:2374` | The docs tell users to put settings in `.env`; the GUI never sees them. | USER-05, RC-29 | Wave 1: `load_dotenv()` at the GUI entry. Wave 6: the GUI is deleted. |
| Secrets are plain strings in the debate config. The whole config is copied into the debate state. | `AD/agents_debate/core/config.py:118,121,151,219`, `AD/agents_debate/orchestrator.py:571` | A DSN password and a model key show up in `repr()` and in anything that saves the state. | DSEC-10, RC-28 | Wave 1 |
| The GUI has a text box for a model API key. | `AD/gui/app.py:1573` | Breaks golden rule 1 of the repo. The page has no login. | RC-16, decision A11 | Wave 1: delete the input. |
| Real credentials are in git history. | `AD/docs/issues/README.md:28` (I-001, open since 2026-09-04) | The `secrets` CI job is red. Nobody has confirmed the values are dead. | DSEC-01, RC-01 | Wave 0 (owner), then Wave 1 |
| AD holds a DSN to the memory database, role `am_app`. | `AD/agents_debate/utils/memory.py:101`, `AD/agents_debate/core/config.py:118` | That login can set any workspace. It skips AM's keys, policy and audit. | DSEC-05, MSEC-02, RC-12 | Wave 8 |
| One shared token guards the control routes. | `AD/agents_debate/server/webhook_server.py:214`, `AD/.env.example:99` | A shared token names nobody. | RC-20 | Wave 5 |
| The GUI trusts a proxy header plus an HMAC secret as identity. | `AD/gui/app.py:560-561`, `AD/.env.example:34-35` | A second identity scheme. With the memory DSN set, one local user cannot start a debate (USER-04, R8). | RC-11 | Wave 6 |
| The child-process allow-lists pass model API keys. | `AD/agents_debate/providers/claude_code_provider.py:45-46`, `AD/agents_debate/providers/codex_provider.py:26` | A key in the operator's shell is handed to the debater. Codex has a shell (DSEC-03). | RC-07, RC-08 | Wave 3 |
| The history scan has no allow file. | `AD/scripts/scan_secrets.py` (`--history`), `AD/.github/workflows/ci.yml:129-131` | Dead values keep the job red for ever. | RC-01, RC-03 | Wave 1 |

## 3. Target for AD

### 3.1 Files (Wave 4, plan row 4.6; closes RC-28, RC-29)

| File | Tracked | Job |
|---|---|---|
| `AD/config/secrets.env.example` | yes | Every variable, with a tag and a one-line comment. No real value. Content in 3.6. |
| `AD/scripts/gen_secrets.sh` | yes | A copy of AM's script, cut down to AD's four generated keys. Same behaviour: copy on first run, back up, fill placeholders only, append missing keys, print names only, honour `SECRETS_ENV`, write mode 600. |
| `AD/scripts/secrets.sh` | yes | Sourced. Exports the file, builds the three DSNs from the passwords, warns by name about placeholders. One thing AM lacks: it refuses to load a file that group or others can read (the same gap as MSEC-11). |
| `AD/secrets.env` | **no** (git-ignored, mode 600) | The one file with real values on a host. `secrets.*.env` and `secrets.env.bak` are ignored too. |
| `AD/config/secrets-history-allow.txt` | yes | Dead blobs the history scan may skip (3.5). Lands in Wave 1. |
| `AD/docs/usage/secrets.md` | yes | The user guide. It replaces the `.env` parts of `AD/docs/DEPLOYMENT.md`. |
| `AD/.env.example` | yes, shrinking | Loses lines wave by wave (section 6). Deleted in Wave 10 with its last line. Dated 2026-11-29 (wave N row N.2; I-100, NEW-724; ruling F108): it stays, with that last line. The template names one variable, `DEBATE_DEBUG` (`tests/test_env_example.py` holds it to that one alone), and a repository `.env` is loaded by the two Python examples alone (`AD/examples/quick_start.py`, `AD/examples/run_provider_debate.py`); the service and the runner never read `.env` and take their settings from `secrets.env` (section 3.2; `AD/docs/usage/secrets.md`, `AD/CONTRIBUTING.md`). Section 6 left `DEBATE_DEBUG` to the logging rows of the plan; none names it, and the tree reads it where a failure is logged, to add the CLI's own words and the full exception at debug level (`AD/agents_debate/utils/diagnostics.py`). Deleting the template would change nothing for the services and would take the examples' one setting with it. |

### 3.2 Rules

1. **Four secrets, generated.** `AD_APP_PASSWORD`, `AD_RUNNER_PASSWORD`, `AD_MIGRATE_PASSWORD` are 64 hex characters, so they need no escaping in a DSN. `AD_SECRET_KEY` is a Fernet key (`cryptography` is already a dependency, `AD/pyproject.toml:44`).
2. **DSNs are built, not stored.** The loader and the compose file build `AD_DSN`, `AD_RUNNER_DSN`, `AD_MIGRATE_DSN` as `postgresql://<role>:<password>@<AD_PG_ADDR>`. A value already set in the environment wins. The base design said the generator writes them; building them at load time keeps each password on one line and makes rotation a one-line edit.
3. **One settings object.** Every new entry point (`serve`, `runner`, `migrate`, `provision`, `mcp serve`) reads the process environment through one pydantic settings model. Secret fields are `SecretStr`. `load_dotenv()` stays only in the legacy entry points until they are deleted. Dated 2026-11-29 (wave N row N.2; I-100, NEW-725; ruling F108): not built, and no such model exists (`pydantic-settings` is declared nowhere in `AD/pyproject.toml`). Each entry point reads the environment where it needs a name: 30 lines in 18 files under `AD/agents_debate/` read it by name (`os.environ.get`, `os.getenv`, `os.environ[...]`), and `provision` and the Feishu bridge hand the whole of it to a reader of their own (`read_settings`, `settings_from`). Rule 4's first half holds without the model: `serve`, `runner` and `migrate` name the key they lack and exit 2 (`AD/agents_debate/faces/http.py`, `runner/__init__.py`, `migrate.py`), `provision` names a missing or placeholder password, and the bridge refuses an environment holding a name it must not have; no name is read in two places with two defaults. Secrets stay out of logs by the filter on the handlers of `serve`, the runner and the bridge (`keep_credentials_out_of_logs`, `AD/agents_debate/utils/diagnostics.py`), not by `SecretStr`. `load_dotenv()` stays in the two Python examples, which are not deleted (the dated note on `.env.example` in 3.1). What the model would add is section 3.3's "never gets" column for the runner and the service: started with a DSN it must never get (`AD_DSN` in the runner's environment, `AD_RUNNER_DSN` in `serve`'s), each goes on to its next check and is not refused, where the bridge is, and 3.3's check for the runner (`pytest -q tests/test_secrets_pattern.py -k process_env`) collects no test. One declared list of names per entry point is where that refusal would live; it is a row of its own, not a dated line.
4. **Fail closed, by name.** `serve` and `runner` refuse to start when a key they need is missing or still a placeholder, and name the key. `agents-debate doctor` prints every key as `set`, `missing` or `placeholder`, never a value. This is the lasting fix for USER-05: a forgotten `source` gives a named error, not a silent default.
5. **Secrets stay out of debate data.** `DebateConfig` (the source of the `config` column of a debate) has no secret field and forbids unknown fields. No event payload, snapshot, export, log line or error body carries a secret. In Wave 1 the four old fields become `SecretStr` and are excluded at `AD/agents_debate/orchestrator.py:571` (DSEC-10).
6. **No model key, no memory DSN.** The example file never lists a name from section 6. `doctor` warns about any name in its environment that ends in `_API_KEY` or `_DSN` and is not in the example file. It matches by pattern, so no removed name has to stay in the code.
7. **Rotation.** Passwords: change the line, run `agents-debate provision` again (it must set the role passwords on every run), restart. `AD_SECRET_KEY`: see "Left out on purpose".

### 3.3 Which process sees which secret

Lands in Wave 4 (API), Wave 5 (runner, seats) and Wave 10 (bridge). It keeps DSEC-05 and MSEC-02 (RC-12) from coming back: no process that runs or serves a debate holds a memory login. Production passes each process only its own lines (systemd `Environment=` lines or compose `${VAR}` lists, as AM does). `source scripts/secrets.sh` is for development. Check (Wave 5): `pytest -q tests/test_secrets_pattern.py -k process_env` starts `runner` with `AD_DSN` set and expects a named refusal. Dated 2026-11-29 (the whole-system review of waves L to N, WS-5; ruling F108 (ii), which recorded this at rule 3 above): that check was never written. The selector collects no test in the tree (`no tests collected (11 deselected)`: `AD/tests/test_secrets_pattern.py` holds eight tests, none of the runner's environment, and `git log -S process_env` finds the string only ever in `AD/tests/service/test_bridge_status.py`), and neither the runner nor `serve` is refused a DSN it must never get (ruling F108 (ii)'s run of 2026-11-29, with throwaway values and nothing else in the environment: started with `AD_DSN` set, the runner goes past its checks and exits 4 on the store it cannot reach, and `serve` with `AD_RUNNER_DSN` set the same way), where the Feishu bridge refuses an environment holding a DSN (`settings_from`, `AD/agents_debate/bridges/__init__.py`; `AD/tests/bridges/test_feishu_route.py`). An operator's shell that sourced every DSN, the documented way, hands the runner the API's. So the column below is what production's environment lines give each process, not what a process refuses: one declared list of names per entry point, and this check with it, is a row of its own on the board (I-100's sibling, opened by the wave N records step), not a dated line.

| Process | Gets | Never gets |
|---|---|---|
| `agents-debate provision` (run once, by hand) | `AM_PG_OWNER_DSN`, the three `AD_*_PASSWORD` | |
| `agents-debate migrate` | `AD_MIGRATE_DSN` | the rest |
| `agents-debate serve` (API) | `AD_DSN`, `AD_SECRET_KEY` (from Wave 9), `AD_PLATFORM_URL`, `AD_TRUSTED_PROXIES`. Dated 2026-11-27: `AD_PUBLIC_URL` left this row, since nothing read it (`7df6b2b`) | `AD_RUNNER_DSN`, `AD_MIGRATE_DSN`, the owner DSN |
| `agents-debate runner` | `AD_RUNNER_DSN`, `AD_SECRET_KEY` (from Wave 9), `AD_ENABLE_CODEX` | `AD_DSN`, `AD_MIGRATE_DSN`, any `ams_` or `sk_am_` credential (must-not-ship 5) |
| Debater CLI child | the allow-list in 3.4 | every `AD_*`, every DSN, every key |
| `agents-debate seat` on a seat host | a seat token in `AGENTS_DEBATE_SEAT_TOKEN` (section 5). Dated 2026-11-29 (wave M row M.4): `AD_ENABLE_CODEX` too, which `--provider codex` reads before any CLI is asked | a member's `sk_am_` key (B5) |
| CLI or MCP client of a person | `AGENTS_MEMORY_API_KEY`, or the session saved by `agents-debate auth login` | server secrets |
| Feishu bridge (Wave 10) | `FEISHU_*`, its own `sk_am_` key | DSNs, `AD_SECRET_KEY` |

The API encrypts a remote agent's credential when an owner registers it. The API's database role has no read grant on that column; only the runner reads it.

### 3.4 Child-process environment allow-list (Wave 3; closes part of RC-07 and RC-08)

AD already builds the child environment from a list. Wave 3 merges the two lists into one, in the shared child-process module, and removes the model keys.

| Kept | Removed |
|---|---|
| `PATH`, `HOME`, `TMPDIR`, `TMP`, `TEMP`, `LANG`, `LC_ALL`, `LC_CTYPE`, `XDG_CONFIG_HOME`, `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, `NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`, `CLAUDE_CODE_OAUTH_TOKEN` and `CLAUDE_CONFIG_DIR` (Claude only; from plan row 1.5), the Windows names already listed, `CODEX_HOME` (Codex only) | `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `OPENAI_API_KEY` |

Rule: a variable that tells a CLI where its **own login** lives may pass. A provider's model API key may not. The plan's "headless login variables" (rows 1.5 and 10.2) fall under the first half; their exact names per CLI version are pinned by the test (to check). `HOME` stays because the CLI login lives there; the runner's OS user owns a home that holds the CLI login and nothing else (B10), and the Claude flags `--setting-sources ""` and `--strict-mcp-config` stop the CLI from loading that user's settings (R10).

This is this document's reading of decision A11 ("no model API key anywhere in AD"). Flipping it keeps the three names in the list and lets a debater CLI run on an API key from the operator's shell.

### 3.5 History scan with an allow file (Wave 1, after the Wave 0 rotation; closes RC-01, part of RC-03)

`AD/scripts/scan_secrets.py --history` reads `AD/config/secrets-history-allow.txt`. One line per finding:

```
<blob id, 12 hex or more>  <path>  <line>  <rule name>  # I-001, rotated <date>
```

| Rule | Why |
|---|---|
| A finding is skipped only when blob id, path, line and rule name all match. | A new leak in the same file is still caught. |
| The file holds no value and no hash of a value. | It is tracked. |
| An entry whose blob is in the tree of `HEAD` fails the scan. | Only dead blobs may be allowed. |
| An entry is added only after the owner writes the rotation date in I-001. | Allowing a live value would hide it. |

The same scan joins `AD/scripts/gate_local.sh` (B21) as step `secrets`, next to `--candidate`. AM's gate scans tracked files only; AD's gate scans history too, because AD's history is where the leak is.

### 3.6 Proposed content of `AD/config/secrets.env.example`

Values are left empty here on purpose. In the real file a `[GENERATED]` line carries a `CHANGEME-...` placeholder so the generator knows it may fill it.

```sh
# config/secrets.env.example: annotated template for agents_debate configuration
# secrets.env (git-ignored, mode 0600) is the ONE file that holds every secret and
# every per-machine setting of the debate product.
#   1. ./scripts/gen_secrets.sh      fills every [GENERATED] value; prints names only
#   2. edit secrets.env              fill the [YOU PROVIDE] lines you need
#   3. source scripts/secrets.sh     exports the file and builds the three DSNs
# Tags: [GENERATED] [YOU PROVIDE] [DEFAULT OK] [OPTIONAL] and [SECRET] / [NOT SECRET].
# A value that is empty or contains CHANGEME, your-, <, example or placeholder is "not set".
# This file never holds a model API key, a memory DSN, or the database owner DSN.

### 1. DATABASE ROLES (schema agents_debate, inside the agents_memory database) ######
# [GENERATED] [SECRET] Password of role ad_app (the API). Data only.
AD_APP_PASSWORD=
# [GENERATED] [SECRET] Password of role ad_runner (the runner). Works only under a lease.
AD_RUNNER_PASSWORD=
# [GENERATED] [SECRET] Password of role ad_migrate (schema changes only).
AD_MIGRATE_PASSWORD=
# [DEFAULT OK] [NOT SECRET] host:port/database of the Postgres that agents_memory uses.
# Empty = 127.0.0.1:5432/agents_memory
AD_PG_ADDR=
# [OPTIONAL] [SECRET] Full DSNs. Leave commented: secrets.sh builds them from the lines
# above. Set one only when your Postgres needs extra options in the DSN.
# AD_DSN=
# AD_RUNNER_DSN=
# AD_MIGRATE_DSN=

### 2. SEALING KEY ####################################################################
# [GENERATED] [SECRET] Fernet key that encrypts the stored credential of each remote
# A2A agent. If you lose it, register those credentials again.
AD_SECRET_KEY=

### 3. WHERE THINGS ARE ###############################################################
# [DEFAULT OK] [NOT SECRET] Internal URL of the agents_memory platform API.
# Empty = http://127.0.0.1:8009. Never a public URL.
AD_PLATFORM_URL=
# [YOU PROVIDE off loopback] [NOT SECRET] Public origin people open, with https://.
# Sets the Secure flag on the session cookie and the links the product prints.
# Empty = loopback development.
# Dated 2026-11-27: AD_PUBLIC_URL= stood here until nothing that read it was found; dropped from the templates in 7df6b2b.
# [OPTIONAL] [NOT SECRET] Addresses of the TLS proxies whose X-Forwarded-For is trusted.
# Comma-separated IPs or CIDRs. Empty = loopback only.
AD_TRUSTED_PROXIES=

### 4. OPT-INS ########################################################################
# [OPTIONAL] [NOT SECRET] Dated 2026-11-27: no runner offers Codex seats. 1 = the in-process
# Codex provider's switch, and it opens nothing until a Codex read canary prints REFUSED (F35; I-082). Empty = Codex off.
# Dated 2026-11-29 (wave L row L.5): the canary exists; a runner offers codex with the switch
# only when that canary printed REFUSED on its host (F35, F99).
AD_ENABLE_CODEX=
# [OPTIONAL] [NOT SECRET] 1 = remote agents on private addresses are allowed.
# Development and tests only. Never set on a shared host.
AD_A2A_ALLOW_LOOPBACK=
# [OPTIONAL] [NOT SECRET] Language of CLI text when no --lang is given: en or zh.
AGENTS_DEBATE_LANG=

### 5. CLIENTS (a person, not the server) #############################################
# [OPTIONAL] [SECRET] Your personal agents_memory access key (sk_am_...). Prefer
# `agents-debate auth login` or a per-shell export over storing it here.
# AGENTS_MEMORY_API_KEY=
# [OPTIONAL] [NOT SECRET] Where the CLI finds the debate API. Empty = http://127.0.0.1:8010
# AGENTS_DEBATE_URL=
# [OPTIONAL] [NOT SECRET] Workspace the CLI acts in. The one name both layers read.
# AGENTS_MEMORY_WORKSPACE_ID=
# [OPTIONAL] [SECRET] Seat token of one connected seat. On the seat host only, never here
# on the server. Prefer --seat-token-stdin.
# AGENTS_DEBATE_SEAT_TOKEN=

### 6. TESTS AGAINST REAL SERVICES ####################################################
# [OPTIONAL] [SECRET] Loopback DSNs of a THROWAWAY Postgres (database name must contain
# qa or test). Leave commented: scripts/gate_local.sh starts its own.
# AGENTS_MEMORY_TEST_QA_DSN=
# AGENTS_MEMORY_TEST_OWNER_DSN=

### 7. FEISHU BRIDGE (Wave 10, only after the rotation in I-001) ######################
# [YOU PROVIDE] [SECRET] One app per bridge process. Values come from the Feishu developer console.
# FEISHU_APP_ID=
# FEISHU_APP_SECRET=
# FEISHU_VERIFICATION_TOKEN=
# FEISHU_ENCRYPT_KEY=            (required: the signature is always checked, ruling F65)
# [YOU PROVIDE] [NOT SECRET] The one chat the bridge listens to.
# FEISHU_GROUP_CHAT_ID=
# Who may pause, resume and stop: a workspace owner binds senders (`agents-debate bridges bind`).
```

### 3.7 Checks

| Wave | Check |
|---|---|
| 1 | `python3 scripts/scan_secrets.py --history` exits 0. `pytest -q tests/test_secret_scanner.py` passes with three new cases: an allowed dead blob is skipped; an allow entry for a blob in `HEAD` fails; a new finding in an allowed file still fails. |
| 1 | `pytest -q tests/test_secrets_pattern.py -k state`: a config built with a probe secret has no probe text in `repr()`, in `model_dump()` JSON, or in the initial debate state. |
| 3 | `pytest -q tests/test_secrets_pattern.py -k child_env`: no name in the child allow-list matches `^AD_` or `^AGENTS_MEMORY_`, or ends in `_DSN`, `_KEY`, `_TOKEN`, `_SECRET`, `_PASSWORD`. |
| 4 | `sh scripts/gen_secrets.sh && python3 -c "import os,stat;assert stat.S_IMODE(os.stat('secrets.env').st_mode)==0o600"`; a second run changes no line. |
| 4 | `pytest -q tests/test_env_example.py tests/test_secrets_pattern.py`: every environment name the code reads is in the example; the example holds no name from section 6; `serve` with one key removed exits non-zero and prints that key's name. |

## 4. The key list

Tags: YP = you provide. GEN = generated. AM = reused from AM (it lives in AM's `secrets.env` or AM's database, not in AD's file). DEF = default OK. OPT = optional. "Wave" is the first wave that needs it.

| Name | Tag | Wave | What it unlocks | Who holds it |
|---|---|---|---|---|
| `AD_APP_PASSWORD` | GEN, secret | 4 | Role `ad_app`: the API's database login | Operator, in `AD/secrets.env` |
| `AD_RUNNER_PASSWORD` | GEN, secret | 4 (role made), 5 (used) | Role `ad_runner`: the runner's login, useful only under a lease | Operator |
| `AD_MIGRATE_PASSWORD` | GEN, secret | 4 | Role `ad_migrate`: schema changes | Operator |
| `AD_SECRET_KEY` | GEN, secret | 9 | Encrypts each remote agent's credential (`agents.credential_enc`) | Operator; API and runner processes |
| `AD_DSN`, `AD_RUNNER_DSN`, `AD_MIGRATE_DSN` | built at load time | 4, 5, 4 | The three connection strings | Nobody stores them |
| `AD_PG_ADDR` | DEF | 4 | Where Postgres is (`host:port/database`) | Operator |
| `AD_PLATFORM_URL` | DEF on loopback, YP elsewhere | 4 | Every identity call (`/am/v1/me`, sign-in, teams, keys) and, from Wave 8, memory tools | Operator |
| `AD_PUBLIC_URL` | YP off loopback | 4 (cookie), 5 (remote people) | Secure cookie; printed links. Dated 2026-11-27: gone, nothing read it (`7df6b2b`) | Operator |
| `AD_TRUSTED_PROXIES` | OPT | 4 (read), 5 (needed off loopback) | Real client addresses behind the TLS proxy (B14) | Operator |
| `AD_ENABLE_CODEX` | OPT | 1 | Codex seats on this runner (D6). Dated 2026-11-27: no runner offers Codex; the variable is the in-process provider's switch alone and opens nothing until a Codex read canary prints REFUSED (`b1ef06f`, `0d0c9bb`; ruling F35; I-082). Dated 2026-11-29 (wave L row L.5): the canary exists (`tests/acceptance/scripts/codex_debater_read_canary.py`); the runner offers `codex`, and the in-process provider runs one, only with the switch and where that canary printed REFUSED (F35, F99). Dated 2026-11-29 (wave M row M.4): `agents-debate seat --provider codex` reads it too, in the seat host's own environment, before it asks the Codex read canary | Operator of that runner; the seat's holder on a seat host |
| `AD_A2A_ALLOW_LOOPBACK` | OPT, development only | 9 | A2A tests against a loopback agent | Developer |
| `AGENTS_DEBATE_LANG` | OPT | 4 | CLI language when `--lang` is absent | Each person |
| `AGENTS_DEBATE_URL` | OPT | 4 | Where the CLI and the stdio MCP server find the debate API. Default `http://127.0.0.1:8010` | Each person |
| `AGENTS_DEBATE_SEAT_TOKEN` | YP, secret | 5 | The seat token of one connected seat (B5), read by `agents-debate seat` and the `turns` commands. `--seat-token-stdin` is the other way in. | The seat holder, on the seat host only |
| `AGENTS_MEMORY_WORKSPACE_ID` | AM, OPT | 4 | The workspace a CLI call acts in; the one name both layers read (MIFC-10) | Each person |
| `AM_PG_OWNER_DSN` | YP, once, typed for one command | 4 | `agents-debate provision`: creates the `ad_*` roles, their limits, and the two grants on the membership lookup (B13) | AM operator. Read at `AM/extensions/memory/provision.py:190`. Not in AM's example. Never in AD's file. |
| `AGENTS_MEMORY_MIGRATE_DSN` | AM | 4 | AM's own migrate applies the one new AM migration | AM operator. AD never reads it. |
| `AGENTS_MEMORY_TEST_QA_DSN` | OPT (the gate makes one) | 4 | Gate tier 2 and the memory contract test (B21) | Developer; throwaway |
| `AGENTS_MEMORY_TEST_OWNER_DSN` | OPT (the gate makes one) | 4 | Provisioning on the throwaway database (`AM/scripts/gate_local.sh:111`). Also missing from AM's example. | Developer; throwaway |
| `AD_SEARCH_INDEX_LIVE` | OPT (one test reads it; nothing in the product does) | L (row L.6) | The opt-in of `tests/service/test_recall_index_live.py`, the semantic recall on a platform with a search index (I-086): `1` with the owner's search stack up. Elsewhere that file prints `SKIPPED: AD_SEARCH_INDEX_LIVE` and carries no `tier2` mark (ruling F100) | The owner, in the shell of that run |
| `AD_SEARCH_INDEX_KEY` | YP for that run, secret | L (row L.6) | That case's starter: a personal key (`sk_am_`) or a session (`ams_`) of the stack's platform, pinned to no workspace. Read by no product code; where the tier-2 settings are, the case makes an account instead (ruling F100) | The owner, in the environment of that run |
| `AGENTS_MEMORY_API_KEY` | AM, per person, secret | 4 | A person's CLI and MCP calls to AD and AM. **Not** for connected seats (B5 corrects the base). AM's key rules are fixed in Wave 2 (MSEC-07, RC-45). | Each person. Minted in AM. |
| `AM_PUBLIC_URL` | AM, DEF | 2 | Base of mailed links today (`AM/config/secrets.env.example:379`) | AM operator |
| `AM_AUTH_LINK_BASE` | AM, OPT, **new** | 2 (added, unset), 6 (set) | Mailed links open the debate origin (B4). Unset = today's behaviour. | AM operator |
| `AM_GATEWAY_TRUSTED_PROXIES`, `AM_RLS_OPTIONAL` | AM, OPT, **new** | 2 | The gateway trusts `X-Forwarded-For` only from the listed proxies (ADV-12). `AM_RLS_OPTIONAL=1` lets `/ready` pass with RLS off (MSEC-05); development only. | AM operator |
| `MAIL_BACKEND`, `MAIL_FROM` | AM, DEF `none` | 6 | Invite, reset and magic-link mail (`:367`, `:369`). With `none` the operator prints a one-time link. | AM operator |
| `RESEND_API_KEY` | AM, YP for `resend`, secret | 6 | Mail through Resend (`:371`) | AM operator |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | AM, YP for `smtp`; the password is secret | 6 | Mail through SMTP (`:373-377`) | AM operator |
| `RATE_LIMIT_PER_SECOND`, `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_IP_PER_MINUTE`, `RATE_LIMIT_BURST_SIZE` | AM, OPT | 2 | The debate API calls AM on every request. With today's defaults a short burst of fast calls from anyone gets 429 for everyone (MCQ-01: from the 21st call; R7 saw it on `/health`). | AM operator |
| `AGENT_TRUSTED_PROXIES` | AM, OPT | 4 | AM counts people, not the debate API, once the API's address is listed here (`:105`; ADV-12). A value replaces the default, so keep the default entry in it. | AM operator |
| `FEISHU_APP_ID`, `FEISHU_APP_SECRET`, `FEISHU_VERIFICATION_TOKEN`, `FEISHU_ENCRYPT_KEY`, `FEISHU_GROUP_CHAT_ID` (ruling F65) | YP, secret except the ids | 1 (old path, in `.env`), 10 (bridge) | D2: the bridge only, and only with rotated secrets | Owner |
| `RAGFLOW_API_KEY`, `RAGFLOW_BASE_URL`, `RAGFLOW_ADMIN_URL`, `RAGFLOW_PROVISIONER_EMAIL`, `RAGFLOW_PROVISIONER_PASSWORD` | AM, OPT | 8 | Semantic recall. Not needed: title-word recall is the default (B22). | AM operator |
| `AM_RAGFLOW_TOKEN_KEYS`, `AM_RAGFLOW_TENANT_SALT` | AM, GEN | 8 | Per-workspace RAGFlow tenants, needed with the row above | AM operator |
| `DASHSCOPE_API_KEY`, `DASHSCOPE_BASE_URL`, `DASHSCOPE_EMBED_MODEL` | AM, OPT; the key is secret | 8 | The embedding model RAGFlow needs (`:266-280`) | AM operator |
| `FIRECRAWL_API_KEY` | not a product key | 0 (rotate) | A developer tool entry only (`AD/.mcp.json:7`). No product code reads it. | Each developer's shell |

One test-only switch is not in the example: `AD_WRITE_GOLDEN=1` rewrites the golden files.

The plan proceeds on these owner decisions; flipping one changes the list as follows.

| Decision | The plan proceeds on | Flipping it changes |
|---|---|---|
| D1 | AM accounts, sessions, teams and keys | AD would need its own password, session and mail secrets; this list would grow by a session key and the mail keys. |
| D2 | Feishu kept as a bridge in Wave 10 | Deleting Feishu removes all seventeen `FEISHU_*` names and section 7 of the example. |
| D3 | A host publishes to memory with their own credential | Automatic publish adds a stored team key, needed from Wave 8, sealed with a second key, `AD_MEMORY_SEAL_KEY`, that only the API process gets. `AD_SECRET_KEY` cannot be reused: the runner holds it from Wave 9 (must-not-ship 5). |
| D6 | Codex off unless `AD_ENABLE_CODEX=1` | On by default removes the variable and makes the Codex login a must on every runner. |
| D7 | Rotate first | No alternative. |

Wave 2 check (AM): `grep -c RATE_LIMIT_ deploy/docker-compose.platform.yml` prints 4 or more, and `pytest -q tests/test_compose_env.py` passes with the new assertion.

## 5. Logins and credentials that are not env keys

| Login | Needed on | Wave | How it is checked | Notes |
|---|---|---|---|---|
| Claude Code CLI login | every runner host and every seat host that plays a `claude_code` seat | 1 | The provider's `readiness()` (B7); the read canary in gate tier 3 | This is the debater's model access. Present on the review host (R10). |
| `CLAUDE_CODE_OAUTH_TOKEN` (headless Claude Code login) | a runner with no browser: a container, a systemd unit, a CI job | 1 (passed to the child, plan row 1.5), 10 (the runner image, row 10.2) | Same readiness check. Without it such a runner reports "not logged in" (CRIT-COV-02) | YP, secret, one per runner. Made by `claude setup-token` on a machine with a browser (needs a Claude subscription). It is a login, not a model API key, so decision A11 holds. It lives in the runner's own environment file (mode 600), never in `secrets.env` of the API |
| Codex CLI login | a runner that sets `AD_ENABLE_CODEX=1`; a seat host that runs `agents-debate seat --provider codex` (dated 2026-11-29, wave M row M.4) | 1, optional (D6) | Same, plus the read canary must be refused on that runner | **Not present on the review host, so Codex was not tested** (R4). Runs as a separate OS user or in a container. |
| Credential of each remote A2A agent | typed by a workspace owner at `agents.register` | 9 | The probe turn (B23) | Bearer or API-key header only. Stored encrypted. Never returned. Not an MCP tool argument (B2). |
| TLS certificate for the public origin | the TLS proxy | 5 (first use off loopback) | `curl -sI https://<origin>/` answers over TLS | AD never reads the certificate. `serve --with-runner` refuses any bind that is not loopback (B10). |

Credentials the product makes at run time. None is an env key and none is in a file under the repo.

| Credential | Made by | Where it lives | Wave |
|---|---|---|---|
| `ams_` session token | AM, at sign-in | Browser cookie `ad_session` (HttpOnly), or the CLI's own credentials file (mode 600) after `agents-debate auth login`. The AD server stores nothing, so it needs no cookie-signing secret. | 4 |
| `sk_am_` access key | AM. From a browser session it needs the password again (B3). | The person's shell (`AGENTS_MEMORY_API_KEY`). The `am` CLI also keeps one in its own profile (`AM/extensions/memory/cli/auth.py:68-69`); `agents-debate` does not read that file. | 4 |
| Seat token | AD, for one registered agent (B5) | Stored hashed in AD. Shown once. Given to the seat client by `--seat-token-stdin` or in `AGENTS_DEBATE_SEAT_TOKEN`. | 5 |
| Turn token | AD, at `turns.next` | Stored hashed. Lives for one turn. | 5 |

## 6. Removed for good from AD

Each name was checked against `AD/.env.example` (line in the second column).

| Name | Line | Wave | Reason |
|---|---|---|---|
| `MODERATOR_LLM_PROVIDER`, `MODERATOR_LLM_MODEL`, `MODERATOR_LLM_API_KEY` | 42, 43, 44 | 3 | The judge runs on a debater CLI (B19). The flow-control model code is deleted. RC-16. |
| `OPENROUTER_API_KEY`, `AI_MODEL` | 6, 7 | 3 | Read only by the deleted model client (`AD/agents_debate/utils/llm.py`). A11. |
| `ANTHROPIC_API_KEY` | 10 | 3 | Same; also leaves the child allow-list (3.4). |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | 13, 14 | 3 | Same; `OPENAI_API_KEY` also leaves the Codex child allow-list. RC-30 drops the unused packages. |
| `MINIMAX_API_KEY`, `MINIMAX_BASE_URL`, `MINIMAX_MODEL` | 17, 19, 20 | 3 | Same. |
| `AI_PROVIDER` | 3 | 3 | No code reads it today. The line is dead. |
| `DEBATE_CONTROL_TOKEN` | 99 | 5 | Every call is a named person or their key, with a role. The control routes go with the old server when live rooms ship. RC-20. |
| `AGENTS_DEBATE_TRUSTED_USER_HEADER`, `AGENTS_DEBATE_USER_ID_SECRET` | 34, 35 | 6 | Read only by the Streamlit GUI, which is deleted. Identity comes from AM (A1). RC-11. |
| `AGENTS_MEMORY_DSN` (in AD) | 28 | 8 | Memory only through the front door (A9). DSEC-05, RC-12. |

Other lines of `AD/.env.example` are not secrets. `WEBHOOK_HOST` and `WEBHOOK_PORT` go with the old server (Wave 5). `DEBATE_TOPIC`, `DEBATE_DESCRIPTION`, `DEBATE_MAX_ROUNDS`, `CLAUDE_MODEL`, `DEBATE_PROVIDER`, `DEBATE_CLI_MODEL` and `DEBATE_WEB_RESEARCH` are read only by scripts under `AD/examples/`, not by `agents_debate/` or `gui/`; they go when those scripts go. `DEBATE_DEBUG` is settled by the logging rows of the plan.

AM side, Wave 8: delete `MODERATOR_LLM_PROVIDER` and `MODERATOR_LLM_MODEL` from `AM/config/secrets.env.example:294-295`, the block at `AM/scripts/secrets.sh:115-131`, and the three table rows at `AM/docs/usage/secrets.md:111-113`.

Check after Wave 8, in AD: `grep -rnE "MODERATOR_LLM|OPENROUTER_API_KEY|OPENAI_API_KEY|OPENAI_MODEL|ANTHROPIC_API_KEY|MINIMAX_|AI_PROVIDER|AI_MODEL|DEBATE_CONTROL_TOKEN|AGENTS_MEMORY_DSN|TRUSTED_USER_HEADER|USER_ID_SECRET" agents_debate/ config/` prints nothing.

## 7. Rotation checklist for D7 (owner action, Wave 0)

What leaked, by provider, file and commit. No value is written here and none was read for this document; only the variable names on the flagged lines were listed.

| Provider | Variable on the flagged lines | Blob | File and lines | Entered in | Removed in |
|---|---|---|---|---|---|
| Firecrawl | `FIRECRAWL_API_KEY` | `4c425dbfd59c` | `.mcp.json:7` | `ebc893e` (2026-08-14) | `6ebeb01` (2026-09-04) |
| Feishu | `FEISHU_APP_SECRET_1`, `_2`, `_3`, `_4` | `87c93a527f9e` | `docs/feishu_setup_guide.md:271,277,283,289` | `55a1fc8` (2026-08-05) | `c1f1a14` (2026-09-03) |
| Feishu | `FEISHU_APP_SECRET_1`, `_2` | `027871f9c8ac` | `docs/DEPLOYMENT.md:235,239,298,302` | `1c67537` (2026-09-01) | `6ebeb01` (2026-09-04) |

None of the three blobs is in the tree of `HEAD`. I-001 says "both Feishu app secrets"; the scan flags four names in the guide. Whether slots 3 and 4 held real values was not checked, so the owner checks all four apps.

Order:

1. Run `python3 scripts/scan_secrets.py --history` in AD and keep the output. It prints blob, path, line and rule, never a value. This is the list of record; it may name more blobs than the three above.
2. Firecrawl: in the provider's dashboard make a new key, then delete the old one. Put the new key in your own shell only. It never goes in a tracked file or in `secrets.env`.
3. Feishu: for each app whose secret is flagged, reset the App Secret in the developer console. Set an Encrypt Key on each app that will be used again (Wave 1 hardening asks for one, DSEC-07).
4. Confirm each old value is refused: a call with the old Firecrawl key answers "unauthorized"; a token request with the old Feishu secret fails (provider behaviour: to check). Type old values with `read -s` so they do not land in shell history. Do not paste them into chat, an issue or a commit.
5. Put the new Feishu secrets in the local `.env` (mode 600) and restart the webhook process (`AD/docs/DEPLOYMENT.md:140`).
6. Write the date and "rotated at the provider" in row I-001 of `AD/docs/issues/README.md` (line 28).
7. Only then (Wave 1): add one line per finding from step 1 to `AD/config/secrets-history-allow.txt` and push. Check: the `secrets` job on PR #2 is green.

## 8. What the owner hands over, and when

Prepare these once. Nothing here is sent by chat or mail; values go straight into `secrets.env` on the host or into the provider's console.

1. **Wave 0.** The rotation in section 7, with the date in I-001. A yes or no on D1 to D6 (silence means the default). Optional: `codex login` on the development host, so Codex seats can be tested (D6).
2. **Wave 1.** Nothing new. The Claude Code CLI login already on the development host is enough.
3. **Wave 2 (AM).** Nothing secret. Decide the four `RATE_LIMIT_*` values for a team deployment, or accept the new defaults.
4. **Wave 4.** The owner DSN of AM's Postgres, typed once for `agents-debate provision` (`AM_PG_OWNER_DSN`). The internal URL of the AM platform (`AD_PLATFORM_URL`). One AM account per person (`am admin users create --email <email>`); each person then makes their own `sk_am_` key.
5. **Wave 5.** A public host name and a TLS certificate for it. (Dated 2026-11-27: `AD_PUBLIC_URL`, named here, was dropped since nothing read it, `7df6b2b`.) The proxy's address for `AD_TRUSTED_PROXIES` and for AM's `AGENT_TRUSTED_PROXIES`. A dedicated OS user for the runner, logged in to Claude Code. Each seat holder logs in to their own CLI on their own machine.
6. **Wave 6.** Mail, if invites should arrive by mail: `MAIL_BACKEND`, `MAIL_FROM`, and `RESEND_API_KEY` or the `SMTP_*` lines, in AM's file. `AM_AUTH_LINK_BASE` set to the public origin. Without mail, the operator prints links.
7. **Wave 8.** Optional, for semantic recall: the RAGFlow and DashScope lines in AM's file. The default recall needs none.
8. **Wave 9.** For each remote agent: its card URL and its credential, typed by a workspace owner at registration.
9. **Wave 10.** For the Feishu bridge: the rotated app id and secret, verification token, encrypt key and chat id; an AM account for the bridge and its `sk_am_` key.

## 9. Local test stack: what is throwaway (B21)

| Tier | Needs | Where the values come from | Prints when it cannot run |
|---|---|---|---|
| 1. No services | nothing | No key, no login, no network. | never skipped |
| 2. Real Postgres and AM platform | a container runtime, or the two test DSNs | The gate starts a Postgres on loopback and builds its owner and QA DSNs itself, as `AM/scripts/gate_local.sh:100-111` does. It runs `SECRETS_ENV=<scratch file> scripts/gen_secrets.sh` to make the three AD passwords and `AD_SECRET_KEY`. The tests create AM accounts, sessions, `sk_am_` keys and seat tokens. `MAIL_BACKEND=none`; the invite test reads the one-time link from AM. `AD_PLATFORM_URL` is loopback. A2A tests use a local agent with `AD_A2A_ALLOW_LOOPBACK=1` and a made-up bearer. | `SKIPPED: AGENTS_MEMORY_TEST_QA_DSN` |
| 3. Live CLIs (opt-in) | a real Claude Code login; a real Codex login only with `AD_ENABLE_CODEX=1` | The login of the person who runs the gate. This is the **single tier that needs a real login**, and the only one that spends quota. | `SKIPPED: CLAUDE_CLI_LOGIN`, `SKIPPED: AD_ENABLE_CODEX`, `SKIPPED: CODEX_CLI_LOGIN` |

No tier needs a model API key, a mail key, RAGFlow, DashScope, Feishu, a TLS certificate or a real AM database. AD copies AM's guard: a test DSN is refused unless its host is loopback and its database name contains `qa` or `test` (`AM/config/secrets.env.example:414-416`). Seats in tiers 1 and 2 are played by the test through the API, not by fake CLIs (must-not-ship 16). The gate lands in Wave 1 with tier 1 and the `secrets` step; tier 2 joins in Wave 4. It closes part of RC-50 (MTO-06) and RC-12 (MEMA-07).

Dated 2026-11-29 (wave L row L.6; ruling F100): one case stands outside these tiers, `tests/service/test_recall_index_live.py`, the semantic recall on the owner's live stack, which has RAGFlow and DashScope (I-086). It is tier 2 by its mark alone and needs none of the tiers' DSNs: it reaches both services through their front doors, takes its credential from the environment (`AD_SEARCH_INDEX_KEY`) and is marked only with `AD_SEARCH_INDEX_LIVE=1`, so no tier runs it uninvited. The guard stands: no test opens a database that is not named for a test.

Check (Wave 4, as built under ruling F25): `sh scripts/gate_local.sh` runs tier 1 only. `sh scripts/gate_local.sh --tier 2` adds tier 2; a tier 2 that cannot run prints its `SKIPPED:` line and the result is INCOMPLETE (non-zero), never a pass. Tier 3 prints its `SKIPPED:` lines until a live login is present.

## Left out on purpose

- **Rewriting git history.** Once the values are dead it adds risk and no safety. AM made the same choice in writing. Decide again before the repository is shared more widely.
- **A key ring for `AD_SECRET_KEY`.** It protects a handful of remote-agent credentials. To rotate it, set a new key and register those credentials again. A ring is worth adding only if D3 is flipped and stored team keys appear.
- **A vault or cloud secret manager.** One file with mode 600 per host is the house pattern in AM. A host that already has a vault can fill the environment from it; the code reads the environment either way.
- **Env keys for AD's own rate limits.** The per-credential limits on turn and intervention routes (B14) start as constants in code.
- **A second token family for the control routes** (debate-security proposal 5). Shared tokens name nobody.
- **AM's `[INIT WRITES]` step, the RAGFlow store passwords, Docmind and the A2A test fleet keys.** AD uses none of them (B24).
- **How a container runner gets its CLI login.** That is plan row 10.2. The rule here stays: a mounted login or a login variable, never a model API key.

## Open risks, each with its first sign

| # | Risk | First sign |
|---|---|---|
| 1 | The owner does not rotate, and work is pushed anyway. | The `secrets` job is still red on PR #2, or an allow line appears while I-001 has no date. |
| 2 | Someone sources AM's `scripts/secrets.sh` in the shell that starts AD. Before Wave 3 that hands `OPENAI_API_KEY` to a Codex child. | `agents-debate doctor` warns about an `_API_KEY` or `_DSN` name it does not know. |
| 3 | A new setting is added to the example but not to the compose or systemd list, as happened to AM's rate limits (MTO-03). | The service starts with a default the operator did not choose; the "every name the code reads" test stays green while the container lacks the value. |
| 4 | `AD_SECRET_KEY` is lost or regenerated on a live host. | Every `a2a` seat fails its start check with a decrypt error. |
| 5 | The same Firecrawl key or Feishu secrets also sit in another repository or in a chat log. | The provider's usage page shows calls after the rotation date. |
| 6 | The CLI needs a variable the trimmed child list no longer passes. | The live canary in tier 3 fails with "not logged in" on a host where the same CLI works by hand. |
| 7 | `AM_AUTH_LINK_BASE` covers three of the four link shapes. B4 names `auth/invite`, `auth/reset`, `auth/magic`; AM also builds `#/password` (`AM/extensions/memory/accounts.py:353`). | A person opens a set-password link and lands on a blank page. |
| 8 | The Codex path ships untested because no host has the login. | Tier 3 has printed `SKIPPED: CODEX_CLI_LOGIN` on every run since Wave 1. |
| 9 | A person stores a personal `sk_am_` key in the server's `secrets.env`, so the loader exports it to every process started from that shell. | `doctor`, run in the server's shell, lists `AGENTS_MEMORY_API_KEY` as `set`. |
