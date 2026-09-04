# 00 · Executive Summary

**Repository:** `agents_debate` · **Branch:** `final-version` @ `995ce76` (2026-09-03) · **Default branch:** `main` (empty)
**Review date:** 2026-09-04 · **Cross-role score:** **4.4 / 10**

## Verdict in one paragraph

The core is real. A LangGraph state machine routes speech between a moderator, N
`agent_*` nodes, and a judge; each debater is a full Claude Code CLI session
launched from an argv list with the instruction on stdin; Stop and @mention
interrupts kill the whole process group so the human wins immediately; the
Streamlit GUI survives a browser refresh by keeping the runner in a server-level
store. That path, on a laptop with `claude` logged in, works and looks good.
Around it, almost every promise the README makes is broken at the point a
stranger would meet it: the clone is empty, `pip install .` produces an
unimportable wheel, Pause is cosmetic, the Docker image has no agent backend,
secrets are committed, the Feishu control plane is open, and the graph crashes
or short-changes the user on rounds past eight.

## Scores by role and dimension

| Lens | Score | One line |
|---|:---:|---|
| Architect | 5.0 | Sound separation of flow-control LLM from debaters; LangGraph reduced to a goto router with a dead node; packaging wrong |
| AI software developer | 4.5 | Subprocess hygiene is right; trust boundary is not, citations are prompt-only, prompt keys mismatch schema |
| Full-stack developer | 4.5 | GUI threading model is correct; Pause, Docker, CLI entrypoint all fail |
| Project manager | 3.5 | No release exists on GitHub; three licenses; stale ownership; no CI |
| First-time user | 4.0 | Live UI is the best part; road to it breaks at clone, install, and import |
| Feature implementation | 4.6 | 7 of 14 advertised features fully implemented, 6 partial, 1 docs-only |
| Code quality | 5.0 | Typed Pydantic config and thin provider ABC; dual stacks, 1524-line GUI, print-only logging |
| Security | 3.0 | Committed key and secrets; unauthenticated control API into Bash-capable agents |
| Testing | 3.0 | Suite is red on a clean checkout; no test touches pause, graph, HITL, GUI, or Feishu |
| Reliability and ops | 4.5 | Stop path is strong; recursion crash, round skipping, no durable checkpoint |
| **Mean** | **4.4** | |

## Top ten, ranked by user impact

| # | Finding | Where | Sev | Fix size |
|---|---|---|:---:|---|
| 1 | Default branch `main` holds two files; README clone yields nothing | `README.md:112`, `origin/main` | Critical | git push |
| 2 | Firecrawl API key committed | `.mcp.json:7` | Critical | rotate + 1 line |
| 3 | Two Feishu app secrets committed in a guide | `docs/DEPLOYMENT.md:234-239, 297-302` | Critical | rotate + 8 lines |
| 4 | Webhook auth skippable; control API open; binds `0.0.0.0` | `webhook_server.py:87, 214-237, 249` | Critical | ~30 lines |
| 5 | Untrusted text reaches `claude -p --permission-mode auto` with Bash/Write/Edit | `claude_code_provider.py:29, 138`; `gui/app.py:840` | High | ~10 lines |
| 6 | GraphRecursionError for max_rounds ≥ 9 with 3 agents (GUI allows 20) | `orchestrator.py:348`; `gui/app.py:504, 757` | High | 2 lines |
| 7 | Stage ladder advances a round on every speech after opening; 3×5 yields 8 speeches | `moderator_node.py:281-296, 330-348` | High | ~15 lines |
| 8 | Pause never clears `pause_event`; `wait_if_paused` returns at once | `message_gateway.py:151-160` | High | 1 line |
| 9 | Wheel omits every subpackage; `pip install .` cannot import | `pyproject.toml:55` | High | 2 lines |
| 10 | Docker image cannot build, become healthy, or run a debate | `Dockerfile:1, 30, 48`; `docker-compose.yml:15, 31`; `.dockerignore:44` | High | ~20 lines or delete |

Finding 7 was found by the reviewer of record while reproducing finding 6; no
fleet reviewer reported it. Details in
[24-reliability-ops.md](24-reliability-ops.md#round-advance).

## What each role would say at the door

- **Architect:** "You built a router, not a graph. Wire TerminationNode with typed
  edges or delete it and the diagram. Fix `packages.find` before anything else."
- **AI developer:** "Argv plus stdin plus killpg is correct. Now give debaters a
  read-only tool allowlist and a temp cwd, because a Feishu group member's text
  currently reaches a shell."
- **Full-stack:** "Your GUI threading is better than most Streamlit apps I have
  seen. Your Pause button lies. Two lines."
- **PM:** "There is no v0.1 on GitHub. Push, tag, pick one license, put yalotein
  in pyproject, add a CI job that installs the wheel."
- **User:** "I cloned, got nothing. Checked out the branch, `streamlit` was missing.
  Ran the example, `import agents_debate` failed. Then the GUI was lovely."
- **Security:** "Rotate the Firecrawl key and both Feishu apps today. Nothing
  here should be exposed past localhost until the control API has a secret."
- **QA:** "`pytest tests/` is red. Three of five test files are scripts. Zero tests
  touch the four features the README leads with."
- **SRE:** "Set `recursion_limit`, fix round advance, add request timeouts, and
  swap MemorySaver for SqliteSaver so `restart: unless-stopped` means something."

## Effort to a truthful v0.1

| Bucket | Items | Estimate |
|---|---|---|
| Secrets and branch | rotate 3 credentials, push `final-version` to `main`, tag, one license | 1 hour |
| One-line correctness | `pause_event.clear()`, `recursion_limit`, `export_path = None`, `packages.find`, streamlit in requirements, `TerminationConfig` export | 1 hour |
| Round advance | filter to `agent_order` members and count per round, not last N | 2 hours + test |
| Control plane | mandatory token, shared secret on `/api/*`, bind loopback, sender filter in long-poll | 3 hours |
| Tool policy | default `disallowed_tools=["Bash","Write","Edit","Task"]`, temp `work_dir` | 1 hour |
| Docker | install Node + Claude CLI, urllib healthcheck, fix env names, or delete from README | 2 hours or 10 minutes |
| Tests | move scripts to `examples/`, add gateway, TestClient, and graph-shape tests, CI | 4 hours |
| Docs truth | default to ProviderAgent everywhere, delete `overview.md`, fix paths, Python floor, stance wording | 2 hours |
| **Total** | | **~2 working days** |

## What not to do yet

Do not add a Codex provider, a second agent stack, GUI memory recall, or a plugin
API until the ten items above are closed. Each of those widens a surface that is
currently mis-described, and the README already promises more than the tree
delivers.
