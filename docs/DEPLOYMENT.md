# Deployment Guide

This guide describes the deployment boundary that the repository actually implements: the debate API with its web app (`agents-debate serve`), the runner that plays debates (`agents-debate runner`), and the store they share in agents_memory's database.

## Release support matrix

| Path | Current capability | Release status |
|---|---|---|
| Source checkout + Python 3.13 | Engine, CLI, debate API, runner, the web app (`pnpm -C web build`), examples, and optional integrations | Primary local path; frozen-candidate acceptance is still required |
| Installed wheel/sdist | Engine, CLI, debate API and runner | Package smoke-tested; the wheel has no web app build and serves the API only |
| Docker/Compose | Two targets from one `Dockerfile`: `api` (`agents-debate serve` + built web app) and `runner` (`agents-debate runner` + pinned musl Claude Code CLI) | Last built, scanned and run in the local gate on the tree of 2026-11-27 (0 HIGH/CRITICAL OS CVEs; the runner image completed one debate with a fake CLI); since then, on every tree of 0.2.0's branch, the audit is skipped and the runner image's test does not run where Docker's engine does not answer (I-089); live headless CLI login requires owner validation |
| Remote browser deployment | Requires a source checkout, an authenticated supported CLI, TLS, and access control | **Not release-qualified yet**; D03-D16 remain open |

Portable acceptance scripts and their safe invocation notes live in [`../tests/acceptance/README.md`](../tests/acceptance/README.md). Host-specific deployment evidence is kept outside the source repository.

0.2.0 (`v0.2.0`, released 2026-12-04 on the owner's word) carries the acceptance spec's verdict `DO NOT RELEASE`: the local gate fails on `secrets-history` (I-001) and the container audit has not run on its tree (I-089). Its three open items are in [the release notes](release_notes_v0.2.0.md#known-open-items).

## Local source deployment

### Prerequisites

- Linux x86_64 with Python 3.13
- `pip` or `uv`
- Claude Code CLI installed and logged in (Codex is offered only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host, ruling F35; see the README)
- Network access to the selected model provider; search services are also contacted when web research is enabled

Other operating systems and Python versions are not release-qualified: this repository has no CI (ruling F12), and the local gate (`scripts/gate_local.sh`) proves only the host it runs on. Operators must validate them in the target environment before relying on them.

### Install and preflight

```bash
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate

python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python --version
```

Before a live run, check that Claude Code is installed with `claude --version`. Its login is probed by one sandboxed call when a debate starts (a runner makes that call when it starts), never by `claude auth status`, which reads settings a debater never loads.

The clone above gives `main`, which is still 0.1.0 and carries this version only once the branch `review/2026-11-21-three-layer-review` is merged into it. The tag was published on 2026-12-04: clone it in place of that clone: `git clone --branch v0.2.0 https://github.com/yalotein/agents_debate.git` (git refuses the folder `agents_debate` while a clone of `main` fills it, so remove that first), or, in a clone of `main`, `git fetch --tags && git checkout v0.2.0` before the install (the [release notes](release_notes_v0.2.0.md#try-it), Where this version lives). `requirements.txt` installs the package editable with the `server` and `dev` extras. Debate participants and the judge use the Claude Code CLI (the judge with web search off; Codex is offered only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host, ruling F35); agents_debate reads no model API key. Web research is enabled by default for CLI providers and can be disabled with `--no-web-search` on the CLI or per debate in its settings.

Do not publish raw CLI authentication/status output in an issue or test report; it can contain machine-specific paths and account metadata.

### Optional configuration

A core debate does not require `.env`: the service and the runner never read `.env`. They take their settings from `secrets.env`: `./scripts/gen_secrets.sh` makes it and `source scripts/secrets.sh` exports it to `agents-debate serve` and `agents-debate runner`; see [secrets](usage/secrets.md). The Python examples load a repository `.env` when there is one (`examples/quick_start.py`, `examples/run_provider_debate.py`; each runs without one), and the template [`.env.example`](../.env.example) names one variable, `DEBATE_DEBUG`, the debug-log switch, and no integration to add. `.env` is git-ignored and must never be committed.

### Start the API, the web app and a runner

Provision and migrate the store once ([secrets](usage/secrets.md)), build the web app, then:

```bash
pnpm -C web install --frozen-lockfile && pnpm -C web build
source scripts/secrets.sh
agents-debate serve --host 127.0.0.1 --port 8010     # the API and the web app; never starts a debater
agents-debate runner --kinds claude_code             # plays queued debates; opens no port
```

Open `http://127.0.0.1:8010` and sign in with an agents_memory account (agents_memory must answer at `AD_PLATFORM_URL`). On one machine for development, `agents-debate serve --with-runner` starts both, on loopback only.

### Optional systemd service definition (example, not host-qualified)

[`deploy/agents-debate.service.example`](../deploy/agents-debate.service.example) is a non-root source deployment template of the runner for Claude Code; it opens no port. Run `agents-debate serve` under its own unit (or the Docker image) on loopback behind the ingress. It is not configured for Codex CLI state: a Codex runner needs `AD_ENABLE_CODEX=1` in its own environment and a Codex read canary that prints REFUSED on its host (`python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live`; on the development host it printed INCONCLUSIVE on 2026-11-29, the CLI not being logged in); adapt and validate the service paths and sandbox before using another provider. Review and adjust its fixed paths before installation. It expects:

- a dedicated `agents-debate` user/group;
- the source checkout and Python 3.13 virtual environment at `/srv/agents-debate`;
- a writable, service-owned cache directory at `/var/cache/agents-debate`;
- the authenticated Claude CLI state directory under that service account's home (`~agents-debate/.claude`), readable and writable only by that service account. Pre-create both `/var/cache/agents-debate` and `~agents-debate/.claude` (`install -d -o agents-debate -g agents-debate -m 0700`) even for headless token logins, otherwise systemd aborts startup with `status=226/NAMESPACE` because `ReadWritePaths=` requires existing paths. The unit sets `CLAUDE_CONFIG_DIR` to the `.claude` directory under that service account's home (matching `ReadWritePaths` in `deploy/agents-debate.service.example`) so Claude CLI writes (including `.claude.json`) stay inside the writable exception under `ProtectHome=read-only`. If you override `CLAUDE_CONFIG_DIR` to a custom path in `/etc/agents-debate/agents-debate.env`, also add that path to `ReadWritePaths=` via a systemd drop-in (`systemctl edit agents-debate.service`). The debater child inherits only an allow list of variables; `CLAUDE_CONFIG_DIR` (to move that state directory) and `CLAUDE_CODE_OAUTH_TOKEN` (a token from `claude setup-token`, kept in the env file below, instead of an interactive login) are on it, as are `ANTHROPIC_AUTH_TOKEN` and `ANTHROPIC_BASE_URL` when they are how the Claude CLI itself logs in (ruling F18), and `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY`. No model API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) reaches a debater; the list lives in `agents_debate/providers/process.py`;
- the runner's `AD_RUNNER_DSN` and headless CLI login variables in `/etc/agents-debate/agents-debate.env`, provisioned separately from an approved secret store and readable only by root (`chmod 600`, owned `root:root`; systemd parses `EnvironmentFile=` as root before dropping privileges to `agents-debate`).

The unit grants write access only to the cache and Claude CLI state paths; the checkout is read-only. `ProtectHome=read-only` narrows home access while the Claude state directory is an explicit writable exception. Keep the env file out of source control, archives, and support logs.

Verified in this repository: unit-file parsing, CLI alignment, F18 environment separation, and security/cgroup directive contracts (`tests/runner/test_systemd_unit.py` and `tests/test_deployment_service_contract.py`). Not yet verified here (requires a real Linux systemd host): `systemd-analyze verify`, starting the unit under systemd, live debate execution under the unit, and reboot/OOM recovery. On a target Linux host, validate and start it with:

```bash
sudo install -d -o agents-debate -g agents-debate -m 0700 /var/cache/agents-debate ~agents-debate/.claude
sudo install -m 0644 deploy/agents-debate.service.example /etc/systemd/system/agents-debate.service
sudo systemd-analyze verify /etc/systemd/system/agents-debate.service
sudo systemctl daemon-reload
sudo systemctl enable --now agents-debate.service
sudo systemctl status agents-debate.service
sudo journalctl -u agents-debate.service -n 50 --no-pager
```

Do not interpret this template as passing D03-D16 until host-qualified.

The example also places the runner and every provider child process in one bounded systemd cgroup: `MemoryHigh=480M`, `MemoryMax=512M`, no cgroup swap, `CPUQuota=200%`, and `TasksMax=256`. `OOMPolicy=stop` stops the whole unit if a process in it hits the memory limit; `Restart=on-failure` allows recovery, with at most three starts per five minutes to prevent an OOM restart loop. These defaults cover the measured current-source single-debate and two-debate workloads, but leave limited headroom at the two-debate peak. Operators must repeat the capacity test with their provider, concurrency, host, and memory backend before raising concurrency or changing the caps. Alert on host available memory and the unit's `memory.events`, `NRestarts`, and recent journal; a cgroup cap does not create host capacity or a capacity alert.

Debates live in the store (schema `agents_debate` of agents_memory's database), not in files. Their transcripts are private user data with no automatic retention limit: back the database up, monitor its growth, and set an operator-owned retention and alert policy. Nothing writes JSON archives any more; archives from earlier versions are imported once with `agents-debate import-archive` ([secrets](usage/secrets.md#import-old-archives)) and then kept or deleted under the same policy.

### CLI and Python entry points

```bash
agents-debate --help
python -m agents_debate --help
python examples/quick_start.py --confirm-live --provider claude_code
```

The last command starts a real debate in this process and may use quota from the selected CLI account. It prints the debate and writes no file.

### Stop and restart

Stop `serve` and `runner` with `Ctrl-C` (SIGTERM for a service). `serve` waits up to 5 seconds for open connections, then cancels what is still open and exits: a browser reading a debate's event stream keeps a connection for as long as the room is open, and without that bound a stop could wait forever. `serve --with-runner` stops its runner next. A runner that stops gives its debate back to the queue; another runner resumes it from the stored snapshot. Restart the runner and every `agents-debate seat` after a Claude Code or Codex CLI update: each asks the read canary once and keeps a REFUSED verdict for its life, so a CLI replaced under a running process is asked again only when that process restarts. Debates played in-process by the Python API do not survive the process; the result it returns holds the transcript.

## Installed package boundary

Install a built artifact with the needed extras, by its path: no package index carries this package, and a bare `agents-debate[server]` is a name pip asks the index for.

```bash
python -m pip install 'agents_debate-0.2.0-py3-none-any.whl[server]'
agents-debate --help
python -m agents_debate --help
```

The package includes `agents_debate/` and the console entry point. It does not include the web app build or `examples/`. Use a source checkout (or the Docker image) for those.

## Docker

`Dockerfile` builds two Alpine 3.24 non-root images (`USER appuser`, uid/gid `10001`) from one file:

```bash
pnpm -C web install --frozen-lockfile && pnpm -C web build
docker build -t agents-debate .                          # default target (api): serve + web/dist
docker build --target runner -t agents-debate-runner .   # runner target: runner + Claude Code CLI
```

- **API image (`target: api`, default):** runs `agents-debate serve` on port 8010 inside the container and serves `web/dist`. It ships no agent CLI and never starts a debater. `docker-compose.yml` publishes it on host loopback only (`127.0.0.1:8010:8010`), read-only, with `cap_drop: ALL`, `no-new-privileges:true`, and `noexec` tmpfs mounts, passing `AD_DSN` and `AD_PLATFORM_URL` from your shell.
- **Runner image (`target: runner`):** runs `agents-debate runner --kinds claude_code`, opens no port, and ships the pinned native musl build of the Claude Code CLI (`/usr/local/bin/claude`, verified by per-architecture SHA-512 during build; no Node runtime). `docker-compose.yml` runs it on its own isolated bridge network (`agents-debate-runner-network`, separate from the API), read-only, with `init: true`, `stop_grace_period: 30s`, `pids_limit: 256`, `mem_limit: 1g`, `cap_drop: ALL`, `no-new-privileges:true`, and `noexec` tmpfs on `/tmp` (`256m`) and `/home/appuser` (`64m`, `uid=10001,gid=10001,mode=0700`).
- **Headless CLI login at run time (never baked into the image):** pass `AD_RUNNER_DSN` and one Claude Code CLI login from ruling F18 — `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`), or `ANTHROPIC_AUTH_TOKEN` with `ANTHROPIC_BASE_URL`, or a read-write mounted config directory with `CLAUDE_CONFIG_DIR`. Never pass `AD_DSN`, `AD_MIGRATE_DSN`, or a model API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`). Pass `AD_SECRET_KEY` as well only if overriding the command to add `--kinds claude_code,a2a`.

Example standalone runner invocation with a headless token (replace the placeholder DSN and supply your token in the calling shell):

```bash
docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges:true \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  --tmpfs /home/appuser:rw,noexec,nosuid,size=64m,uid=10001,gid=10001,mode=0700 \
  -e AD_RUNNER_DSN -e CLAUDE_CODE_OAUTH_TOKEN \
  agents-debate-runner
```

Verified locally: `bash scripts/scan_container.sh` builds and scans both `api` and `runner` with Trivy (0 HIGH/CRITICAL OS CVEs), `/usr/local/bin/claude --version` executes cleanly in the hardened Alpine container, and `tests/runner/test_runner_image.py` (tier-2 gate) runs the container against Postgres with a fake debater CLI to claim and complete a debate. A live debate with a real `CLAUDE_CODE_OAUTH_TOKEN` must be validated by the operator with their own login.

## Remote deployment security contract

The remote path is a release requirement but is not yet qualified. Until D03-D16 have frozen-candidate evidence, do not expose this application to the public internet or describe it as production-ready.

The accepted topology must be:

```text
Browser -- HTTPS + authentication/private access --> reverse proxy
                                                    |
                                                    v
                                      127.0.0.1:8010 agents-debate serve (API + web app)
                                      agents-debate runner + selected CLI login (no port)
                                      agents_memory and its database (the store)
```

Required controls:

- Run as a dedicated non-root service user.
- Bind `agents-debate serve` to loopback; never publish it directly.
- Put TLS and private-network access in front of it; people sign in with their agents_memory accounts.
- Keep provider credentials outside the repository, image, logs, and frontend.
- Back up the database with tested restore.
- Verify one- and two-debate isolation, restart, disk pressure, upstream outage, and process cleanup.

A reverse-proxy snippet alone is not acceptance evidence. The final runbook will be published only after a clean remote host and a browser-only client complete the full workflow.

## Feishu

The webhook server (`agents_debate.server.webhook_server`), its `/api/control/*` routes and `DEBATE_CONTROL_TOKEN`, the in-process Feishu bot agents and the long-poll client were removed (plan row 5.6). Pause, resume and stop are `debates.pause`, `debates.resume` and `debates.stop` on the debate API. Feishu returned as a bridge that is an ordinary client of that API (plan row 10.1): `agents-debate bridge feishu` runs on its own, holds the key of its own member account and the Feishu app's settings, no database credential, and listens on one route for Feishu's event subscription. Setup, bindings and the owner's live-group steps: [usage/feishu-bridge.md](usage/feishu-bridge.md).

## agents_memory boundary (required)

agents_memory is a required prerequisite: it owns sign-in, workspaces and keys, hosts the Postgres database containing schema `agents_debate`, and provides shared memory. `agents-debate serve`, `agents-debate runner` and `agents-debate doctor` fail with an actionable error when agents_memory or its database is unreachable. agents_debate reaches agents_memory only through its HTTP front door at `AD_PLATFORM_URL`, with the caller's own credential; no memory database login is configured and no agents_memory package is installed. See [agents_memory integration](agents_memory_integration.md). During a running debate, recall at start degrades safely if memory is transiently unavailable, and the UI/export must not claim successful recall in that state.

## Operations and limitations

- Logs and the database hold private debate text. Protect them as user data.
- agents_debate has no account system of its own: sign-in, workspaces and keys are agents_memory's. Network exposure is still decided at the tested ingress.
- Provider speech duration is measured in minutes, not HTTP-request latency.
- Debates are retained without an application-level age/count limit or automatic pruning. Monitor the database size and set an operator-owned capacity alert and retention policy appropriate for the deployment. Before any manual pruning, take and verify a backup, confirm the retention decision with the data owner, and test restoration.
- The local gate does not certify 24x7 operation, deployment concurrency, backup/restore, upgrade, or disaster recovery. Validate each claim in the target environment before relying on it.

### Operator incident checklist (local/source deployment)

Run `serve` and `runner` under a supervisor where possible. For a manual local run, keep each PID and a private log file so the exact process can be stopped without killing unrelated Python processes:

```bash
umask 077
mkdir -p .run
agents-debate serve --host 127.0.0.1 --port 8010 >.run/serve.log 2>&1 &
printf '%s\n' "$!" >.run/serve.pid
```

Check health from the host (HTTP 200 means the API is serving; `/ready` also checks its database and agents_memory; neither proves CLI authentication or that a debate can complete):

```bash
curl --fail --silent --show-error http://127.0.0.1:8010/health
curl --fail --silent --show-error http://127.0.0.1:8010/ready
agents-debate doctor
```

For an incident, first capture UTC time, release/commit identifier, symptom, and whether a debate was running. Inspect only the private application logs and the relevant process or service-manager status. Logs can contain user data; do not paste raw logs into tickets or chat. Redact debate text, paths, account identifiers, tokens, and credentials before sharing a minimal excerpt.

Stop the exact manually launched process, then verify it has exited. A service manager should instead use its scoped stop/status commands; do not use broad `pkill python` commands.

```bash
kill -TERM "$(cat .run/serve.pid)"
for attempt in $(seq 1 20); do
  kill -0 "$(cat .run/serve.pid)" 2>/dev/null || break
  sleep 1
done
kill -0 "$(cat .run/serve.pid)" 2>/dev/null && echo 'process still running'
```

Record incident start/end (UTC), affected version, impact, evidence/log locations, actions and outcomes, data-loss assessment, follow-up owner, and next review date.

### Backup and restore

The debates are rows in agents_memory's database (schema `agents_debate`); back that database up with agents_memory's own procedure and test the restore on an empty database. Keep the exact source release/tag, the non-secret configuration template, and any operator-managed service definition as separate versioned deployment inputs. Restore `secrets.env` and provider authentication only through the deployment's access-controlled secret-management process; never bundle them with a backup or copy them into a test report. A full host recovery is unqualified until it is exercised end to end on a clean host (D14).

## License

This project is licensed under the Mozilla Public License 2.0. See [`LICENSE`](../LICENSE).
