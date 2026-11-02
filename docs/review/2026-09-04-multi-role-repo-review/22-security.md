# 22 · Security

**Lens:** auth, subprocess, SSRF, secrets, webhook verification, control plane, tool sandbox, Docker
**Score:** **3.0 / 10**
**Bottom line:** The product ships a live third-party API key in a tracked file, exposes an unauthenticated control plane and webhook on 0.0.0.0, never verifies Feishu events (token check is skipped when absent, encrypt key is a no-op stub), and feeds that untrusted chat text into Claude Code subprocesses that run with Bash/Write/Edit on the host. Do not deploy outside a trusted LAN until the key is rotated and auth is added.

Findings below were written by the security reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

Scope: authentication, subprocess handling, SSRF, secrets, webhook verification, control plane exposure, agent tool sandbox, Docker hardening, and .env.example. Findings cite repository-relative paths and line numbers from the reviewed checkout; personal workstation paths are intentionally omitted.

### Score

| Dimension | Score (0-10) | Note |
|---|---|---|
| Secrets | 1 | Live Firecrawl key tracked in git |
| Webhook verification | 1 | Token optional, encrypt key stub |
| Control plane auth | 1 | `/api/control/*` open on 0.0.0.0 |
| Agent tool sandbox | 3 | Bash/Write/Edit on by default, cwd = server dir |
| Subprocess hygiene | 8 | argv lists, stdin instruction, killpg |
| Docker | 4 | Non-root user, but image cannot run as documented |
| SSRF / egress | 5 | Keys default to an undocumented proxy domain |
| Licensing / metadata | 4 | MPL-2.0 file vs MIT metadata |
| **Overall** | **3 / 10** | Not safe to expose beyond a trusted LAN |

### What is done well

- Subprocess calls never use `shell=True`; the untrusted instruction goes to stdin (`proc.communicate(input=instruction, ...)`, claude_code_provider.py:141) and the command is an argv list (lines 97-124).
- Stop/interrupt kills the whole process group: `os.killpg(os.getpgid(proc.pid), signal.SIGKILL)` (claude_code_provider.py:62).
- Dockerfile:34-39 creates `appuser` and switches to it; .dockerignore drops `.claude`, `.env.local`, and `tests`.
- `.gitignore` covers `.env`, `.envrc`, and `.streamlit/secrets.toml`; `git ls-files` shows no committed .env.
- No `pickle`, `eval`, `exec`, or `yaml.load` in the package.
- The webhook path ignores `sender_type == "app"` (webhook_server.py:113-115).
- The GUI key input uses `type="password"` (gui/app.py:821).

### Findings (worst first)

**SEC-1 Critical, secrets. `.mcp.json:7`**
`"FIRECRAWL_API_KEY": "fc-<redacted>"` is tracked (`git ls-files .mcp.json`) and was added in commit ebc893e. The branch is pushed. Rotate the key and replace the literal with `${FIRECRAWL_API_KEY}`.

**SEC-2 Critical, webhook verification. `agents_debate/server/webhook_server.py:87`**
```python
if event.token:
    expected_token = app.verification_tokens.get(bot_id, os.getenv(...))
    if expected_token and event.token != expected_token:
        raise HTTPException(status_code=401, detail="Invalid token")
```
Both guards are attacker-controlled or empty: `token: Optional[str] = None` (line 26), `app.verification_tokens = verification_tokens or {}` (line 53), and `MultiFeishuBotManager.from_env` reads only `FEISHU_ENCRYPT_KEY_{i}`, never the verification token (feishu_provider.py:437-445). A POST with no `token` field reaches `handle_command(content)` (line 121) or `gateway.request_interrupt(content)` (line 200). This is unauthenticated remote control of the debate plus prompt injection.

**SEC-3 High, unauthenticated control plane. `webhook_server.py:214-243, 249, 286`**
`/api/control/pause`, `/resume`, `/stop`, and `/api/status` have no auth. `run_server(host: str = "0.0.0.0")` and `__main__` binds `host="0.0.0.0"`. `/resume` takes arbitrary JSON `message` and stores it via `gateway.request_interrupt(message)` (line 226); agent_node.py:210-214 wraps it as `[Interrupt] ...` in a Human message that the next agent sees.

**SEC-4 High, agent tool sandbox. `agents_debate/providers/claude_code_provider.py:29, 138, 232-241`**
`permission_mode: str = "auto"`, `cwd=work_dir or os.getcwd()`, and the provider advertises `Bash`, `Write`, `Edit`, `Task`. The GUI only sets `"disallowed_tools": [] if enable_research else ["WebSearch", "WebFetch"]` (gui/app.py:840). Untrusted text from SEC-2/SEC-3 enters the stdin instruction through `get_debate_history(state, max_messages=10)` (provider_agent.py:88). A prompt-injection payload becomes host command execution as the app user, which in Docker can read the `.env` mounted at `/app/.env` (docker-compose.yml:16).

**SEC-5 High, webhook verification. `feishu_provider.py:334-341`**
`verify_event` returns `True` in both branches (`# For now, return True (trust all events)`) and has no callers. `.env.example:52` still advertises `FEISHU_ENCRYPT_KEY_1`. Operators get a false sense of authentication. `cryptography==44.0.2` is already pinned (requirements.txt:22), so implementing Feishu AES decrypt and signature check has no new dependency cost.

**SEC-6 High, auth. `docker-compose.yml:9-10`, `gui/app.py:470-476`**
`ports: - "8501:8501"` publishes an unauthenticated Streamlit app on all interfaces; `start_debate` constructs `DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")`. Anyone reaching 8501 can start debates and inject prompt text, which per SEC-4 drives Bash/Write.

**SEC-7 Medium, SSRF/egress. `agents_debate/utils/llm.py:212, 362`; `.env.example:17`**
MiniMax traffic and the API key default to `https://<private-gateway-host>/openai/v1`, a proxy not documented anywhere in the repo. Default to the official endpoint or require the base URL to be set explicitly.

**SEC-8 Medium, Docker. `Dockerfile:11-15, 48`; `docker-compose.yml:14, 31-32`**
The image installs only `gcc g++`, yet `HEALTHCHECK` runs `curl` and the GUI needs the `claude` CLI (`disabled=not cli_provider.is_available()`, gui/app.py:855). Compose exports `FEISHU_APP_ID` while the code reads `FEISHU_APP_ID_{i}`, and it mounts `./config` which does not exist. The container will be permanently unhealthy and the Start button permanently disabled.

**SEC-9 Medium, auth. `feishu_longpoll_client.py:369-372`**
The long-poll path calls `gateway.request_interrupt(content)` for every non-mention message and never checks `sender_type`, unlike the webhook path. Any group member, or the bots' own replies fetched from `/im/v1/messages`, can steer or halt the debate.

**SEC-10 Low, subprocess. `claude_code_provider.py:119-120`**
`--append-system-prompt` puts the persona on argv, visible in `ps` to other local users. Use a file or prepend to stdin.

**SEC-11 Low, control plane correctness. `gui/app.py:923`; `message_gateway.py:156-160, 247`**
`request_pause` only sets `pause_requested`; nothing ever calls `pause_event.clear()` (grep returns no hits) and `check_pause` has no callers. `wait_if_paused` therefore never blocks, so the GUI Pause button is a no-op. The one human safety control in the UI does not work.

**SEC-12 Low, licensing. `LICENSE:1`; `README.md:7, 244`; `pyproject.toml:15`**
LICENSE is `Mozilla Public License Version 2.0`; README badges and pyproject say MIT.

### Leads checked and dropped

- `pytest.mark.skipif("not os.getenv('OPENROUTER_API_KEY')")` (tests/test_basic.py:104): pytest evaluates string conditions, so the test is not unconditionally skipped. Not a finding.
- `docs/assets/feishu/06-credentials.png`: shows App ID `cli_<redacted>` with the secret masked. App IDs are not secrets; no finding.
- `origin/main` contains only `.gitignore` and `LICENSE` (`git show origin/main --stat`). Not a security issue, but a clone of the default branch is empty; noted in recommendations.

### Recommendations

1. Rotate the Firecrawl key today and remove the literal from `.mcp.json`.
2. Make Feishu token verification mandatory, load `FEISHU_VERIFICATION_TOKEN_{i}` in `from_env`, and implement encrypt-key decryption.
3. Add a shared-secret dependency to every `/api/*` route; default both servers to `127.0.0.1`.
4. Ship a restrictive default tool policy for Claude Code (allow WebSearch/WebFetch, deny Bash/Write/Edit/Task), run in a temp `work_dir`, and mark injected human text as untrusted.
5. Repair the Docker image (curl, claude CLI, `FEISHU_*_1` env names) or remove the compose quick start from the README.
6. Add `self.pause_event.clear()` to `request_pause`.
7. Filter long-poll messages by sender type and allowlist.
8. Align the license across LICENSE, README, and pyproject, and push the product to the default branch.
