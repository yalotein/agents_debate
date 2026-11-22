# Deployment Guide

This guide describes the deployment boundary that the repository actually implements: the debate API with its web app (`agents-debate serve`), the runner that plays debates (`agents-debate runner`), and the store they share in agents_memory's database.

## Release support matrix

| Path | Current capability | Release status |
|---|---|---|
| Source checkout + Python 3.13 | Engine, CLI, debate API, runner, the web app (`pnpm -C web build`), examples, and optional integrations | Primary local path; frozen-candidate acceptance is still required |
| Installed wheel/sdist | Engine, CLI, debate API and runner | Package smoke-tested; the wheel has no web app build and serves the API only |
| Docker/Compose | The debate API and the web app; no runner, no agent CLI | Builds and scans clean; debates need a runner elsewhere |
| Remote browser deployment | Requires a source checkout, an authenticated supported CLI, TLS, and access control | **Not release-qualified yet**; D03-D16 remain open |

Portable acceptance scripts and their safe invocation notes live in [`../tests/acceptance/README.md`](../tests/acceptance/README.md). Host-specific deployment evidence is kept outside the source repository.

## Local source deployment

### Prerequisites

- Linux x86_64 with Python 3.13
- `pip` or `uv`
- Claude Code CLI or Codex CLI installed and logged in (Codex also needs `AD_ENABLE_CODEX=1`; see the README)
- Network access to the selected model provider; search services are also contacted when web research is enabled

Other operating systems and Python versions are not release-qualified by the standard CI workflow; operators must validate them in the target environment before relying on them.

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

Before a live run, verify the selected login with `claude --version` or `codex --version`.

`requirements.txt` installs the package editable with the `server` and `dev` extras. Debate participants and the judge use the selected Claude Code or Codex CLI (the judge with web search off); agents_debate reads no model API key. Web research is enabled by default for CLI providers and can be disabled with `--no-web-search` on the CLI or per debate in its settings.

Do not publish raw CLI authentication/status output in an issue or test report; it can contain machine-specific paths and account metadata.

### Optional configuration

```bash
cp .env.example .env
```

A core debate does not require `.env`. Only add the integrations you use. `.env` is git-ignored and must never be committed. The authoritative variable names and security notes are in [`.env.example`](../.env.example); deployment guides do not duplicate that list. Database passwords and per-host settings of the tenant store live in `secrets.env` instead; see [secrets](usage/secrets.md).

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

[`deploy/agents-debate.service.example`](../deploy/agents-debate.service.example) is a non-root source deployment template of the runner for Claude Code; it opens no port. Run `agents-debate serve` under its own unit (or the Docker image) on loopback behind the ingress. It is not configured for Codex CLI state; adapt and validate the service paths and sandbox before using another provider. Review and adjust its fixed paths before installation. It expects:

- a dedicated `agents-debate` user/group;
- the source checkout and Python 3.13 virtual environment at `/srv/agents-debate`;
- a writable, service-owned cache directory at `/var/cache/agents-debate`;
- the authenticated Claude CLI state directory under that service account's home, readable and writable only by that service account. The debater child inherits only an allow list of variables; `CLAUDE_CONFIG_DIR` (to move that state directory) and `CLAUDE_CODE_OAUTH_TOKEN` (a token from `claude setup-token`, kept in the env file below, instead of an interactive login) are on it, as are `ANTHROPIC_AUTH_TOKEN` and `ANTHROPIC_BASE_URL` when they are how the Claude CLI itself logs in (ruling F18), and `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY`. No model API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) reaches a debater; the list lives in `agents_debate/providers/process.py`;
- the runner's `AD_RUNNER_DSN` and other secret-bearing environment values in `/etc/agents-debate/agents-debate.env`, provisioned separately from an approved secret store and readable only by root and the service group.

The unit grants write access only to the cache and Claude CLI state paths; the checkout is read-only. `ProtectHome=read-only` narrows home access while the Claude state directory is an explicit writable exception. Keep the env file out of source control, archives, and support logs. The unit has not been installed or started under a real system manager, tested across reboot, or qualified for production. Do not interpret this template as passing D03-D16.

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

Stop `serve` and `runner` with `Ctrl-C` (SIGTERM for a service). A runner that stops gives its debate back to the queue; another runner resumes it from the stored snapshot. Debates played in-process by the Python API do not survive the process; the result it returns holds the transcript.

## Installed package boundary

Install a built artifact with the needed extras:

```bash
python -m pip install "agents-debate[server]"
agents-debate --help
python -m agents_debate --help
```

The package includes `agents_debate/` and the console entry point. It does not include the web app build or `examples/`. Use a source checkout (or the Docker image) for those.

## Docker

`Dockerfile` builds the debate API with the built web app (`pnpm -C web build` first; the image copies `web/dist`) and runs `agents-debate serve` on port 8010 inside the container. `docker-compose.yml` publishes it on host loopback only, read-only, with all capabilities dropped, and passes `AD_DSN` and `AD_PLATFORM_URL` from your shell. The image has no agent CLI, so it runs no debater: run `agents-debate runner` on a host where the CLI is logged in. A runner image is plan Wave 10.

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

## Optional agents_memory boundary

agents_debate reaches agents_memory only through its HTTP front door at `AD_PLATFORM_URL`, with the caller's own credential; no memory database login is configured and no agents_memory package is installed. See [agents_memory integration](agents_memory_integration.md). The core debate must continue when memory is unavailable, and the UI/export must not claim successful recall in that state.

## Operations and limitations

- Logs and the database hold private debate text. Protect them as user data.
- agents_debate has no account system of its own: sign-in, workspaces and keys are agents_memory's. Network exposure is still decided at the tested ingress.
- Provider speech duration is measured in minutes, not HTTP-request latency.
- Debates are retained without an application-level age/count limit or automatic pruning. Monitor the database size and set an operator-owned capacity alert and retention policy appropriate for the deployment. Before any manual pruning, take and verify a backup, confirm the retention decision with the data owner, and test restoration.
- Standard CI does not certify 24x7 operation, deployment concurrency, backup/restore, upgrade, or disaster recovery. Validate each claim in the target environment before relying on it.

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
