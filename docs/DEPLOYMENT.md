# Deployment Guide

This guide describes the deployment boundary that the repository actually implements. It intentionally does not present the Docker GUI shell as a working debate deployment.

## Release support matrix

| Path | Current capability | Release status |
|---|---|---|
| Source checkout + Python 3.13 | Engine, CLI, GUI, examples, and optional integrations | Primary local path; frozen-candidate acceptance is still required |
| Installed wheel/sdist | Engine, CLI, and webhook server | Package smoke-tested; GUI is not included in package artifacts |
| Docker/Compose | Streamlit GUI shell only; no authenticated debater CLI | **Unsupported for debates** |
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

`requirements.txt` installs the package editable with the `server`, `gui`, `memory`, and `dev` extras. Debate participants and the judge use the selected Claude Code or Codex CLI (the judge with web search off); agents_debate reads no model API key. Web research is enabled by default for CLI providers and can be disabled with `--no-web-search` in the CLI or in the GUI's advanced settings.

Do not publish raw CLI authentication/status output in an issue or test report; it can contain machine-specific paths and account metadata.

### Optional configuration

```bash
cp .env.example .env
```

A core debate does not require `.env`. Only add the integrations you use. `.env` is git-ignored and must never be committed. The authoritative variable names and security notes are in [`.env.example`](../.env.example); deployment guides do not duplicate that list. Database passwords and per-host settings of the tenant store live in `secrets.env` instead; see [secrets](usage/secrets.md).

### Start the GUI

```bash
streamlit run gui/app.py \
  --server.address 127.0.0.1 \
  --server.port 8501 \
  --server.headless true
```

Open `http://127.0.0.1:8501`. The GUI requires the source checkout because `gui/` is deliberately not included in the wheel or sdist package.

### Optional systemd service definition (example, not host-qualified)

[`deploy/agents-debate.service.example`](../deploy/agents-debate.service.example) is a loopback-only, non-root source deployment template for Claude Code. It is not configured for Codex CLI state; adapt and validate the service paths and sandbox before using another provider. Review and adjust its fixed paths before installation. It expects:

- a dedicated `agents-debate` user/group;
- the source checkout and Python 3.13 virtual environment at `/srv/agents-debate`;
- writable, service-owned archive/cache directories at `/var/lib/agents-debate/outputs` and `/var/cache/agents-debate`;
- the authenticated Claude CLI state directory under that service account's home, readable and writable only by that service account. The debater child inherits only an allow list of variables; `CLAUDE_CONFIG_DIR` (to move that state directory) and `CLAUDE_CODE_OAUTH_TOKEN` (a token from `claude setup-token`, kept in the env file below, instead of an interactive login) are on it, as are `ANTHROPIC_AUTH_TOKEN` and `ANTHROPIC_BASE_URL` when they are how the Claude CLI itself logs in (ruling F18), and `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY`. No model API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) reaches a debater; the list lives in `agents_debate/providers/process.py`;
- optional secret-bearing environment values in `/etc/agents-debate/agents-debate.env`, provisioned separately from an approved secret store and readable only by root and the service group.

The unit grants write access only to archive, cache, and Claude CLI state paths; the checkout is read-only. `ProtectHome=read-only` narrows home access while the Claude state directory is an explicit writable exception. Keep the env file out of source control, archives, and support logs. The example has syntax/path validation and a separate transient user-manager lifecycle probe; the system-level unit itself has not been installed or started under a real system manager, tested across reboot, or qualified for production. The user-manager probe does not exercise the unit's `User=`/`Group=` identity. Do not interpret this template as passing D03-D16.

The example also places the GUI and every provider child process in one bounded systemd cgroup: `MemoryHigh=480M`, `MemoryMax=512M`, no cgroup swap, `CPUQuota=200%`, and `TasksMax=256`. `OOMPolicy=stop` stops the whole unit if a process in it hits the memory limit; `Restart=on-failure` allows recovery, with at most three starts per five minutes to prevent an OOM restart loop. These defaults cover the measured current-source single-debate and two-debate workloads, but leave limited headroom at the two-debate peak. Operators must repeat the capacity test with their provider, concurrency, host, and memory backend before raising concurrency or changing the caps. Alert on host available memory and the unit's `memory.events`, `NRestarts`, and recent journal; a cgroup cap does not create host capacity or a capacity alert.

Archives default to `outputs/` for foreground source runs. The service template explicitly relocates them to `/var/lib/agents-debate/outputs`; that directory contains private debate transcripts, has no automatic retention limit, and must be writable only by the service identity, backed up, monitored for disk growth, and covered by an operator-owned retention/alert policy. Do not use a developer checkout's `outputs/` directory as the production data path.

### CLI and Python entry points

```bash
agents-debate --help
python -m agents_debate --help
python examples/quick_start.py --confirm-live --provider claude_code
```

The last command starts a real debate and may use quota from the selected CLI account. Completed and aborted transcripts are written under `outputs/`. Archives retain an allowlist of non-secret debate settings for review; API keys, memory DSN/credentials, custom system prompts, provider internals, and workspace payloads are excluded. Transcripts themselves may still contain private debate text.

### Stop and restart

Stop Streamlit with `Ctrl-C`. A completed JSON archive survives restart. An in-flight LangGraph checkpoint does not survive process restart; the abort path exports the transcript collected so far. Durable in-flight recovery is tracked as [I-016](issues/2026-09-04-durable-checkpoint-store.md).

## Installed package boundary

Install a built artifact with the needed extras:

```bash
python -m pip install "agents-debate[server]"
agents-debate --help
python -m agents_debate --help
```

The package includes `agents_debate/` and the console entry point. It does not include `gui/` or `examples/`. Use a source checkout for those surfaces.

## Docker decision for v0.1

Docker Path B is frozen for v0.1: Docker is not a supported deployment path.

`Dockerfile` and `docker-compose.yml` create only a development preview of the Streamlit shell. The image does not contain an authenticated Claude Code or Codex CLI session, so the GUI disables Start and cannot produce a debate. Do not use this image for local acceptance, production, or remote deployment.

The shell remains loopback-bound in Compose. Its presence does not prove Docker support. Work needed for a real image is tracked in [I-015](issues/2026-09-04-docker-image-cannot-run-debates.md).

## Remote deployment security contract

The remote path is a release requirement but is not yet qualified. Until D03-D16 have frozen-candidate evidence, do not expose this application to the public internet or describe it as production-ready.

The accepted topology must be:

```text
Browser -- HTTPS + authentication/private access --> reverse proxy
                                                    |
                                                    v
                                      127.0.0.1:8501 Streamlit
                                      source checkout + selected CLI login
                                      persistent outputs/
```

Required controls:

- Run as a dedicated non-root service user.
- Bind Streamlit and the webhook service to loopback; never publish them directly.
- Put TLS and authentication or private-network access in front of Streamlit.
- Keep provider credentials outside the repository, image, logs, and frontend.
- Persist `outputs/` with least-privilege permissions and tested backup/restore.
- Set `DEBATE_CONTROL_TOKEN` before enabling `/api/*`; never put it in a URL.
- Set per-bot `FEISHU_VERIFICATION_TOKEN_1..4` for a public Feishu webhook.
- After rotating either token family, restart the webhook process so the app and bot manager load the new values; the old value must no longer be accepted.
- Verify one- and two-debate isolation, restart, disk pressure, upstream outage, and process cleanup.

A reverse-proxy snippet alone is not acceptance evidence. The final runbook will be published only after a clean remote host and a browser-only client complete the full workflow.

## Feishu webhook

Follow the [Feishu setup guide](feishu_setup_guide.md). The server defaults to loopback:

```bash
python -m agents_debate.server.webhook_server
```

That module starts a standalone receiver only. Run it with one Uvicorn worker: webhook replay deduplication is process-local and is not shared across workers or restarts. Because the message gateway and active debate are process-local, it cannot deliver live interrupts to a debate in another process. For integrated Feishu debates, use `python examples/feishu_debate.py webhook --confirm-live` (which hosts Uvicorn and the debate in one process) or the `longpoll` mode. Use an authenticated/TLS ingress or tunnel for Feishu delivery. Webhook operation fails closed, on every bind, for bots that do not have a corresponding verification token. Only messages from `FEISHU_GROUP_CHAT_ID` reach the debate; it is required, and without it every message is refused and the standalone receiver does not start. Events older than 300 seconds, or with no creation time, are dropped. The co-hosted control API stays disabled until `DEBATE_CONTROL_TOKEN` is set.
Webhook requests must use `application/json` or an `application/*+json` media type and are limited to 1 MiB by default; oversized webhook and resume-control requests receive 413, while unsupported webhook media types receive 415. Embedding applications may pass a different positive `max_request_body_bytes` value to `create_app()`.

## Optional agents_memory boundary

The DSN alone is not enough: the sibling `agents_memory` package must also be importable. See [agents_memory integration](agents_memory_integration.md). The core debate must continue when memory is absent or unavailable, and the UI/export must not claim successful recall in that state.

## Operations and limitations

- Logs and archives may contain private debate text. Protect them as user data.
- The application has no built-in GUI account system. Remote access control belongs at the tested ingress.
- Provider speech duration is measured in minutes, not HTTP-request latency.
- Archives are retained without an application-level age/count limit or automatic pruning. Their count and disk usage grow with completed/partial debates. Monitor both the filesystem and archive directory (for example, `df -h outputs` and `du -sh outputs`) and set an operator-owned capacity alert/retention policy appropriate for the deployment.
- Before any manual pruning, take and verify a backup, confirm the retention decision with the data owner, and test restoration. Do not delete archives merely to recover space without preserving the required history.
- If automatic archive writing fails, the debate result may still be available in the current GUI session but is not durable in archive history. The Results page warns about the failed save; check disk space/permissions, then retry Export JSON after the storage issue is resolved.
- Standard CI does not certify 24x7 operation, deployment concurrency, backup/restore, upgrade, or disaster recovery. Validate each claim in the target environment before relying on it.

### Operator incident checklist (local/source deployment)

Keep the service in the foreground under a supervisor where possible. For a manual
local run, retain the PID and a private log file so the exact process can be stopped
without killing unrelated Python processes:

```bash
umask 077
mkdir -p .run
streamlit run gui/app.py --server.address 127.0.0.1 --server.port 8501 \
  --server.headless true >.run/streamlit.log 2>&1 &
printf '%s\n' "$!" >.run/streamlit.pid
```

Check health from the host (HTTP 200 means Streamlit is serving; it does not prove
selected CLI authentication, provider reachability, or that a debate can complete):

```bash
curl --fail --silent --show-error http://127.0.0.1:8501/_stcore/health
```

For an incident, first capture UTC time, release/commit identifier, symptom, and
whether a debate was active. Inspect only the private application log and relevant
process/service-manager status. Logs can contain user data; do not paste raw logs
into tickets or chat. Redact debate text, paths, account identifiers, tokens, and
credentials before sharing a minimal excerpt. Check storage without deleting data:

```bash
df -h outputs
du -sh outputs
tail -n 200 .run/streamlit.log
```

Stop the exact manually launched process, then verify health is unavailable and
the process has exited. A service manager should instead use its scoped stop/status
commands; do not use broad `pkill python` commands.

```bash
kill -TERM "$(cat .run/streamlit.pid)"
for attempt in $(seq 1 20); do
  kill -0 "$(cat .run/streamlit.pid)" 2>/dev/null || break
  sleep 1
done
kill -0 "$(cat .run/streamlit.pid)" 2>/dev/null && echo 'process still running'
```

If disk pressure is suspected, preserve archives, capture `df`/`du` output and
filesystem alerts, and stop new debates if there is a risk of failed writes. Do not
prune until the data owner approves retention, a backup is made, and restoration is
verified. Record incident start/end (UTC), affected version, impact, evidence/log
locations, actions and outcomes, data-loss assessment, follow-up owner, and next
review date. The operator must define a capacity alert threshold for the actual
filesystem; this project has no automatic retention or universal safe threshold.

### Archive backup and restore

Stop the application (or use a filesystem snapshot) before taking a consistent archive backup. This archive-only procedure does not back up the complete deployment. Keep the exact source release/tag, non-secret configuration template, and any operator-managed service definition as separate versioned deployment inputs. Restore secret-bearing `.env`/provider authentication only through the deployment's access-controlled secret-management process; never bundle it with debate archives or copy it into a test report.

```bash
tar -czf /secure-backups/agents-debate-archives.tar.gz -C outputs .
tar -tzf /secure-backups/agents-debate-archives.tar.gz
mkdir -m 700 -p /srv/agents-debate-restored/outputs
tar -xzf /secure-backups/agents-debate-archives.tar.gz \
  --no-same-owner -C /srv/agents-debate-restored/outputs
AGENTS_DEBATE_OUTPUTS_DIR=/srv/agents-debate-restored/outputs \
  streamlit run gui/app.py --server.address 127.0.0.1 --server.port 8501
```

Open Results and confirm the restored archive is readable. This restores historical JSON records only; it does not restore an in-flight LangGraph checkpoint, memory database state, credentials, or a runnable debate session.

For a full host recovery, check out the same source release and restore its non-secret configuration and service definition before provisioning secrets separately. The checked-in systemd example is a service definition artifact, but systemd-based recovery remains unqualified until the unit is installed, started, stopped, restarted, and tested after reboot on a clean host. D14 remains open until that end-to-end restore is exercised.

## License

This project is licensed under the Mozilla Public License 2.0. See [`LICENSE`](../LICENSE).
