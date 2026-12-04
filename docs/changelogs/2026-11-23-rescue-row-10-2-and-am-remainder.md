# 2026-11-23 · Rescue row 10.2 (runner image & systemd) and agents_memory remainder

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-325 to NEW-341; NEW-069 and NEW-070 closed).

Row 10.2 ran in its own worktree (`rescue/w10-runner-image`) and was cherry-picked onto the review
branch (`7369363`, `3ae56bf`). The agents_memory remainder (`rescue/am-w10-remainder`) was
fast-forwarded onto `rescue/2026-11-21-memory-hardening` (`e305c85b`, `4e6b8ccd`).

## What was done

- **Runner Docker image (10.2, closes RC-23).** Multi-stage `Dockerfile` now builds both the API
  image (`--target api`, default) and the runner image (`--target runner`, Alpine 3.24 + pinned
  native musl Claude Code CLI verified by per-arch SHA-512, non-root `appuser` 10001:10001 with
  root-owned `/app` and mode `0700` `/home/appuser`). `docker-compose.yml` adds an isolated
  `agents-debate-runner` service (`read_only: true`, `cap_drop: ALL`, `no-new-privileges:true`,
  `init: true`, `stop_grace_period: 30s`, PID/memory caps, no inbound port, separate network away
  from the API). `.dockerignore` excludes `.env*`, `*.env`, `secrets.env*`, and `web/node_modules`.
- **Container scan & tests.** `scripts/scan_container.sh` builds and scans both `api` and `runner`
  with Trivy (0 HIGH/CRITICAL OS CVEs on both). `tests/runner/test_runner_image.py` runs the real
  runner image on tier 2: verifies `/app` is unwritable without `--read-only`, `/home/appuser` is
  `0700`, the real `/usr/local/bin/claude` fails closed on `claude_read_canary()` with `--network
  none`, and a fake CLI inside the container completes a queued debate end to end.
- **Systemd unit contract.** `deploy/agents-debate.service.example` sets default
  `CLAUDE_CONFIG_DIR=<service-home>/.claude` under `ProtectHome=read-only`, documents
  `root:root` mode `0600` for `/etc/agents-debate/agents-debate.env` and pre-creating
  `ReadWritePaths`, and is pinned by `tests/runner/test_systemd_unit.py`. Operational docs
  (`docs/DEPLOYMENT.md`, `docs/installation.md`, `docs/usage/secrets.md`, `scripts/README.md`,
  `README.md`, `README_zh.md`) updated to match.
- **Hermetic tier-1 tests.** `tests/test_basic.py` and `tests/test_run_provider_debate_smoke.py`
  now stub `readiness()` / `create_provider()` instead of invoking the live Claude CLI in shells
  without a login.
- **agents_memory remainder (`NEW-069`, `NEW-070`).** `repo_reads.py` (which was at 500 lines) is
  split cleanly into `repo_reads.py` (379 lines) and `repo_provenance.py` (136 lines, `e305c85b`);
  `repo_memories.py` stays at 284 lines. All six Workbench date displays honor the chosen language
  via `formatDate()`, guarded against invalid timestamps (`4e6b8ccd`) and covered by
  `tests/test_memory_web_workbench.py`.
- **Review & checks.**
  - Row 10.2 review: 12 findings (2 High downgraded to Medium by skeptic), all 12 fixed in
    `3ae56bf`. Merged `ad-review` tier-2 gate on `3ae56bf` (against agents_memory `4e6b8ccd`):
    every step PASS (tests 899 passed, ruff, black, mypy 88 files, web, secrets-self-test,
    secrets-tracked, dependency-audit, container-audit on both `api` and `runner`, wheel, tier2
    136 passed) except `secrets-history` (I-001).
  - agents_memory remainder review: 2 Low findings, both fixed in `4e6b8ccd`. Full gate on
    `4e6b8ccd`: `result: PASS` (unit 1144, memory-gates 12, platform-db 1187, e2e 14, restore 24
    migrations, ad-contract 8 passed, coverage 90%, js 8 passed, image PASS).

## Blocked on the owner

- **Live headless Docker runner debate** with a real `CLAUDE_CODE_OAUTH_TOKEN` (or F18 login):
  build `--target runner` and run `docker run --rm --name agents-debate-runner --read-only
  --cap-drop ALL --security-opt no-new-privileges:true --tmpfs /tmp:rw,noexec,nosuid,size=256m
  --tmpfs /home/appuser:rw,noexec,nosuid,size=64m,uid=10001,gid=10001,mode=0700 -e AD_RUNNER_DSN
  -e CLAUDE_CODE_OAUTH_TOKEN agents-debate-runner` against a reachable store.
- **Real Linux systemd start** (dev machine is macOS): install
  `deploy/agents-debate.service.example` on the target Linux host, run `sudo systemd-analyze verify
  /etc/systemd/system/agents-debate.service`, then `sudo systemctl daemon-reload && sudo systemctl
  enable --now agents-debate.service`.
