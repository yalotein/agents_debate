# 14 · First-Time User

**Lens:** usage patterns, user logic, onboarding, bilingual UX, failure messages, Feishu setup burden
**Score:** **4.0 / 10**
**Bottom line:** The GUI path is genuinely good once it is running (refresh-safe, interrupts, CLI check), but a first-time user following README step by step hits an empty default branch, a quick start that cannot launch (streamlit not in requirements, package not importable), a Feishu example that demands a MiniMax API key despite "no LLM API keys needed", a Pause button that does not pause, and a Stance selector the engine throws away. The docs contradict each other on license, Python version, provider policy, and file locations.

Findings below were written by the first-time user reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

Branch reviewed: `final-version` in the reviewed checkout. All claims below cite repository-relative file:line references; personal workstation paths are intentionally omitted.

### Score

| Dimension | Score (1-10) | Note |
|---|---|---|
| Onboarding (clone to first debate) | 2 | Default branch empty, streamlit missing, package not importable |
| Usage patterns / user logic | 4 | Pause is a no-op; stance selector ignored |
| Failure messages | 5 | GUI CLI check is good; headless path fakes a debate |
| Bilingual UX | 7 | Full LANGUAGES dict; nav titles hardcoded bilingual |
| Feishu setup burden | 3 | 2-4 apps, 4 scopes, admin approval, script needs MiniMax key |
| Docs truthfulness | 3 | License, Python version, provider policy all contradict |
| **Overall** | **4** | Strong live UI, broken road to reach it |

### The happy path, as it actually plays out

**Step 0, clone.** README.md:112 says `git clone https://github.com/yalotein/agents_debate.git`. The local `origin/main` tracking ref contains exactly two files (`git ls-tree -r origin/main --name-only` prints `.gitignore` and `LICENSE`; single commit `7eaab04 Initial commit`). Everything the README describes lives on `final-version`. A first-time user clones an empty repo.

**Step 1, install.** README.md:114 `pip install -r requirements.txt`. requirements.txt has no streamlit entry; Dockerfile:24-25 literally says `# Install Streamlit separately (not in requirements.txt)`. Step 3 (README.md:120 `streamlit run gui/app.py`) fails with command not found. The headless fallback `python examples/quick_start.py` fails too: examples/quick_start.py:19 imports `agents_debate.orchestrator` with no sys.path shim and README never says `pip install -e .`. The GUI only works because gui/app.py:21 inserts the repo root into sys.path itself.

**Step 2, verify claude.** `claude --version` (README.md:117) is the only step that works as written.

**Step 3, the GUI.** Once you get streamlit installed by hand, the GUI is the best part of the product. gui/app.py:749-751 warns bilingually when the CLI is missing and gui/app.py:852 disables Start. Refresh mid-debate is handled properly: gui/app.py:390-410 restores orchestrator, runner and thread config from a `@st.cache_resource` store (gui/app.py:420-427) so the stream reattaches rather than orphaning the worker. Stop really kills the subprocess tree (gui/app.py:934-945 calling `provider.stop()`, claude_code_provider.py:60-62 `os.killpg`).

Then two things lie to you inside the configure page:

- **Stance.** gui/app.py:713-721 offers support/oppose/neutral and gui/app.py:731-735 puts it in `AgentConfig`. orchestrator.py:226-232 calls `create_provider_agent(name=..., persona=agent_config.role, ...)` and never passes stance; provider_agent.py:59 hardcodes `stance="neutral",  # Placeholder`. The placeholder then leaks: agent_node.py:85 tells an @mentioned agent `Your stance: {agent.stance}` (always neutral) and agent_node.py:381 stores `stance=agent.stance` into agents_memory. The Live page still renders the badge you chose (gui/app.py:647-651), so nothing reveals the discrepancy. README.md:138-140 shows `stance="support"` / `"oppose"` in its own example. Only examples/HOW_TO_DEBATE.md:15 is honest: "persona-based debate doesn't use preset stances".
- **Pause.** gui/app.py:923 calls `request_pause()`; message_gateway.py:151-160 sets `pause_requested = True` and nothing else. `pause_event` is set at construction (message_gateway.py:32-33) and a grep for `pause_event.clear` across `agents_debate/` and `gui/` returns nothing. `wait_if_paused` (message_gateway.py:247) therefore returns immediately, and `check_pause` (message_gateway.py:222-232) is never called by any node. The UI shows paused while agents keep spending Claude Code sessions. Resume (gui/app.py:930) sets an already-set event.

**Missing claude CLI, headless.** examples/quick_start.py:71-74 never calls `is_available()`. claude_code_provider.py:172-175 catches the Popen `FileNotFoundError` as `Call failed: ...`; provider_agent.py:113 returns `"(X failed to speak: ...)"` as if it were a speech. The user sits through every round of failure strings and quick_start.py:92 prints "Debate completed!".

### The Feishu admin's path

docs/feishu_setup_guide.md is well made (screenshots exist under docs/assets/feishu, scope table at :60-65, troubleshooting at :158-165, and gui/app.py:1410-1450 auto-detects `FEISHU_APP_ID_N` and the chat id). The tax is real though: :7 budgets "~15 minutes per bot ... at least 2 bots ... ~30-60 minutes total", :42 "2-4 total", each app needs four scopes including the sensitive `im:message.group_msg` (:63), and :97-105 requires a released version approved by an org admin. README.md:156 understates this as "grant the im:message scopes".

After all that, the documented command `python examples/feishu_debate.py` (README.md:159) does not use Claude Code at all. examples/feishu_debate.py:49-52 reads `AI_PROVIDER` defaulting to `minimax` and calls `create_llm_client(provider=provider)`; utils/llm.py:340-341 raises `ValueError("API Key not found for minimax")` when the key is absent, and :248-249 invokes the function with no try/except. Agents are `FeishuDebateAgent(... llm_client=llm_client ...)` (:88-96). This contradicts README.md:106 and README_zh.md:103 ("no LLM API keys needed") and CLAUDE.md:30-31's golden rule. The bot-name mapping is hardcoded to 支持者/反对者/中立者 (:59-63), so an admin who names apps "Pro/Con" as README.md:156's English wording invites will never get @mentions routed. Fewer than two bots only prints a warning (:42-43) and continues.

Webhook mode adds a security hole the guide calls optional: webhook_server.py:87 only verifies when `event.token` is present, so an event without a token passes; `/api/control/pause|resume|stop` (:214-236) have no auth and `resume` injects arbitrary text via `request_interrupt`; the server binds `0.0.0.0` (:286). docs/FEISHU_MENTION_GUIDE.md:48 labels the token "Optional but Recommended" and :80-93 tells you to expose it with ngrok.

### Docker

README.md:98 promises "Docker Compose, one command". Dockerfile:11-15 installs only gcc and g++; there is no Claude Code CLI in the image, so the container's Start button is permanently disabled by gui/app.py:852. Dockerfile:46 healthchecks with curl that the Dockerfile never installs. docker-compose.yml:14 mounts `./config`, which does not exist.

### Docs that contradict each other

- License: LICENSE:1 is MPL-2.0; README.md:7,244, README_zh.md:7,246, pyproject.toml:14,19 say MIT.
- Python: docs/DEPLOYMENT.md:13 "3.9+", pyproject.toml:10 ">=3.10", README.md:105 "3.11+".
- Provider policy: CLAUDE.md:30-33 forbids API providers; CLAUDE.md:60-64 recommends OpenRouter; docs/architecture/overview.md:15 recommends PersonaAgent; cli.py:50-53 demands `OPENROUTER_API_KEY`; orchestrator.py:49 defaults `use_provider_agent=False`.
- Paths: CLAUDE.md:12 links a root HOW_TO_DEBATE.md (it is in examples/); CLAUDE.md:26, AGENTS.md:27 and docs/installation.md:56 describe a `config/` directory that does not exist; examples/HOW_TO_DEBATE.md:29 says `conda activate agents_debate`; ENVIRONMENT.md:28-30 says the code "needs to be adapted for LangGraph 1.x" while requirements pins 0.3.21.
- Packaging: pyproject.toml:55 `packages = ["agents_debate"]` and `build/lib/agents_debate` contains only five top-level files, so a non-editable install cannot import `agents_debate.core`. Author and URLs still say xiaozhou (pyproject.toml:12,50-52).
- Minor: `TerminationNode` is exported (nodes/__init__.py:6,11) but orchestrator only adds moderator, judge_node and agent nodes (orchestrator.py:270,278,284). README.md:123 tells English readers to hit "🚀 开始辩论" while the English UI says "🚀 Start Debate" (gui/app.py:260); the GUI defaults to Chinese (gui/app.py:136) and nav titles are hardcoded bilingual (gui/app.py:1244-1250).

### Findings (ranked)

1. **Critical** README.md:112: default branch has only LICENSE and .gitignore.
2. **High** README.md:114: streamlit absent from requirements; package not importable for quick_start.
3. **High** examples/feishu_debate.py:49: Feishu path needs MiniMax key, uses LLM agents.
4. **High** gui/app.py:923 + message_gateway.py:151: Pause never blocks.
5. **High** gui/app.py:713 + provider_agent.py:59: stance collected then discarded.
6. **High** LICENSE:1 vs README/pyproject: MPL-2.0 vs MIT.
7. **High** Dockerfile:11,46: no claude CLI, no curl; compose mounts missing config/.
8. **High** webhook_server.py:87,214-236: optional token, unauthenticated control API on 0.0.0.0.
9. **Medium** examples/quick_start.py:71: no CLI check; fake debate of failure strings.
10. **Medium** CLAUDE.md:12 and friends: dead paths, version and policy contradictions.
11. **Medium** pyproject.toml:55: wheel omits subpackages; stale author/urls.
12. **Medium** docs/feishu_setup_guide.md:7: 2-4 app tax, hardcoded Chinese names, no abort under 2 bots.

### Recommendations

1. Put the code on `main`, add `streamlit` to requirements.txt, and replace step 1 with `pip install -e .`.
2. `self.pause_event.clear()` inside `request_pause` fixes Pause for both GUI and /api/control in one line.
3. Pass stance through `create_provider_agent` into the system prompt, or delete the selector and the README stance example.
4. Rebuild examples/feishu_debate.py on ProviderAgent (examples/test_feishu_provider_agent.py already exists) and abort under two bots.
5. Call `is_available()` in `DebateOrchestrator.setup` when `use_provider_agent=True`.
6. Enforce the verification token when configured and protect `/api/control/*`.
7. One doc pass: single license, Python >=3.10, ProviderAgent-only wording everywhere, real paths, drop `config/` and the stale ENVIRONMENT.md note.
8. Either bake Claude Code into the Docker image with a documented login mount, or remove the Docker promise until v1.0.
