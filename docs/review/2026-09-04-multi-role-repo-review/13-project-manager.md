# 13 · Project Manager

**Lens:** product vs claims, branch and release, docs truth, roadmap, ownership, license, install path
**Score:** **3.5 / 10**
> Reviewer's original score was **35 / 100**; normalised to **3.5 / 10** for the cross-role table.
**Bottom line:** v0.1 exists as a real product on `final-version`, but GitHub `main` is empty, the advertised clone+run path fails, the license is legally contradictory, and Docker/pause/auth/tests are not shippable. Do not tag or merge until those are fixed.

Findings below were written by the project manager reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

**Score: 35 / 100.** The debate engine, Streamlit GUI, Feishu path, and agents_memory rewrite on `final-version` are real work. They are not a release. GitHub `main` is empty, the license text disagrees with every badge, and a new teammate following README cannot clone, install, or pause a debate as documented.

| Dimension | Score | Notes |
|---|---|---|
| Product vs claims | 5/10 | GUI/Feishu/ProviderAgent exist; pause, Docker, CLI defaults do not match the README |
| Branch / release | 1/10 | `origin/main` is LICENSE + .gitignore; no `v0.1.0` tag |
| Docs truth | 4/10 | Polished README sitting on broken clone/install and three licenses |
| Roadmap | 4/10 | Phase 1-6 on the feature branch are done; Phase 4 release actions are still open |
| Ownership | 3/10 | Runtime remote is yalotein; package metadata is still xiaozhou |
| License | 1/10 | MPL file, MIT badges, Apache sentence |
| Install path | 2/10 | Missing streamlit, empty main, Docker without `claude` or `curl` |

## What is actually v0.1

On `final-version` this is a working multi-agent debate product: LangGraph orchestrator, ProviderAgent via Claude Code CLI, bilingual Streamlit UI, Feishu bots, optional agents_memory. `CHANGELOG.md` dated 2026-09-01 and `docs/release_notes_v0.1.0.md` describe that surface honestly, including Codex as a stub. `docs/plans/20260901_plan_completion_and_docs.md` marks Phase 1-6 complete (memory rewrite, ruff/black, docs, GUI, README). That is not vapor.

What is vapor is the *shipping* surface. `origin/HEAD` points at `origin/main`. `git ls-tree origin/main` is two files. There are no tags. Plan item 4.4 is still unchecked: login, PR, merge main, tag. README clone URL (`README.md:112`) therefore yields an empty tree. Calling this v0.1 on GitHub is false.

## Clone + run is not a path

Even after checking out `final-version`:

1. `pip install -r requirements.txt` does not install Streamlit. Dockerfile line 23 says so in a comment. README then runs `streamlit run gui/app.py`.
2. The documented 10-line API imports `TerminationConfig` from `agents_debate`. Package `__init__.py` does not export it.
3. `pyproject.toml` `packages = ["agents_debate"]` will omit `agents/`, `core/`, `nodes/`, and friends from a real wheel. Editable install hides it.
4. Docker Compose mounts `./config` (directory does not exist), passes `FEISHU_APP_ID` instead of `FEISHU_APP_ID_1`, HEALTHCHECKs with `curl` on `python:3.11-slim`, and never installs Claude Code CLI. Debaters cannot run in the advertised container.
5. Python floor is 3.9 (DEPLOYMENT), 3.10 (pyproject/CONTRIBUTING), and 3.11 (README badge). ENVIRONMENT.md pins LangGraph 1.2.9 against `requirements.txt` 0.3.21.

`examples/quick_start.py` is the one entry that matches the architecture (ProviderAgent + claude_code). CLI `check_environment` still demands `OPENROUTER_API_KEY` and constructs `DebateOrchestrator()` with `use_provider_agent=False`.

## License, ownership, secrets

`LICENSE` is Mozilla Public License 2.0. README, pyproject, and CONTRIBUTING say MIT. DEPLOYMENT.md says Apache 2.0. That is a legal defect, not a docs nit.

Package authors and URLs still name `xiaozhou` / `github.com/xiaozhou/agents_debate`. Origin is `github.com/yalotein/agents_debate`. Issues in the README go to yalotein; PyPI metadata would send them to xiaozhou. There is no `.github/` (no CI, no issue templates, no CODEOWNERS).

`docs/DEPLOYMENT.md:234-239` pastes live Feishu app ids and app secrets. Rotate them.

## Claims that fail in the product

- **Pause / resume.** `MessageGateway.request_pause` sets a boolean and never `pause_event.clear()`. `wait_if_paused` returns immediately. The Live page Pause button is cosmetic.
- **Webhook / control API.** Token is checked only if the event carries one. `/api/control/*` has no auth. Server binds `0.0.0.0`.
- **Tests.** **[Correction]** The `skipif` string is a valid pytest condition; that lead was refuted. What stands: `pytest tests/` fails on a clean checkout (`ImportError: AgentType`), `test_human.py` is a script. `test_orchestrator_provider.py` is a live demo that pytest will collect. CONTRIBUTING's `pytest tests/` is unsafe. README's narrower invocation is the only honest one, and there is no CI to enforce it.
- **Architecture.** CLAUDE.md forbids LLM API keys; default orchestrator, `quick_debate()`, and CLI still use DebateAgent + OpenRouter. `docs/architecture/overview.md` still recommends PersonaAgent. TerminationNode is exported and never `add_node`'d. `thread_id` is hardcoded `"debate_session_1"`. `enable_research` is not a `DebateConfig` field. CodexProvider is a stub. `gui/app.py` is 1524 lines. Claude Code default `permission_mode` is `"auto"` with Bash/Write/Edit advertised; the GUI only optionally strips WebSearch/WebFetch.

Roadmap checks v0.1 as done, including HITL and Docker, then lists "one-command Docker deploy" again under v1.0. Pick one.

## Recommendations (ship order)

1. Stop advertising a release until `main` contains the product and `v0.1.0` is tagged.
2. One license, rotated Feishu secrets, yalotein ownership in pyproject.
3. Make README clone+run true: streamlit in requirements, TerminationConfig export, `find_packages`, hermetic pytest in Actions.
4. Fix pause (`pause_event.clear`), webhook auth, and the unauthenticated control API.
5. Default ProviderAgent everywhere the CLI/API is public. Hide Codex and the extra agent classes from v0.1.
6. Either repair Docker (curl, claude, env names) or delete it from v0.1 copy.

A teammate can develop on `final-version` today if they already have Claude CLI, Streamlit, and this review. A stranger following the README cannot. That is the release gate.
