# 00 · Executive Summary

**Repository:** `agents_debate` · **Branch:** `main` @ `2fa5079` (pushed 2026-09-26, the product) · **Review date:** 2026-10-04
**Cross-role score:** **5.85 / 10 fleet mean · 5.45 critic-adjusted** (September: 4.4) · 2 Critical, 16 High, 45 Medium, 19 Low confirmed after adversarial verification; 0 refuted

## Verdict in one paragraph

The September review's code findings are genuinely closed — all eight Criticals from that review are fixed in-tree or closed by recorded decision, the suite went from red to 62-green, pause/stop/recursion/webhook-auth/tool-policy all hold under re-reading, and the branch was pushed to main. What broke since is the *perimeter*: the Python-3.13 migration was half-landed (pip now refuses the interpreter the README blesses, and **CI on main has been red since 2026-09-26** with two independent causes nobody recorded), the v0.1.0 release that the changelog says was "tagged" never was, and the repo is still private while the README addresses a stranger. Under the hood, the review's execution pass found the product's four differentiators are one wiring step short of true: citation "verification" is a regex that stamps fake DOIs as verified (0 citations captured across all 56 real archives), @mention replies are generated without ever seeing the mention, the consensus score is an LLM-invented number or word-overlap, and memory recall is computed per speech and then discarded. The engine is real; the frame around it — install, release, CI, and the trust claims — is what v0.1 work must finish before v0.2 features.

## Scores by role and dimension

| Lens | Score | One line |
|---|:---:|---|
| Architect | 6.0 | Engine honest now; install floor, dual deps, and a doc that draws a different graph remain |
| AI software developer | 5.0 | Subprocess lifecycle right; citations laundered, mentions blind, webhook fails open |
| Full-stack developer | 6.0 | GUI/worker contract is textbook; packaging floor, compose names, healthcheck fail |
| Project manager | 5.5 | M1-M6 executed and evidenced; tag, visibility, CI, board truth still open |
| First-time user | 4.0 | GUI genuinely works; the road to it breaks at clone, floor, and login-check |
| Feature implementation | 6.5 | 9/14 IMPLEMENTED; every remaining gap is a differentiator one wiring step off the path |
| Code quality | 5.5 | Zero bare excepts, real tests; 258 prints, drifting dual stacks, five oversized files |
| Security | 6.5* | Control plane fails closed; example path fails open, sandbox permits egress |
| Testing | 6.5* | Hermetic graph-level suite; citation layer and provider untested, CI red |
| Reliability and ops | 6.5 | Recursion/round/kill fixes hold; ingest can wedge forever, no reaper on host death |
| **Fleet mean** | **5.85** | *Critic adjusts security→~3.5, testing→~5.0, user→5.0; adjusted mean **5.45** |

## Top ten, ranked by user impact

| # | Finding | Where | Sev | Fix size |
|---|---|---|:---:|---|
| 1 | Repo private, no release: the README's first command fails for its audience | `README.md:112` + GitHub | Critical | visibility decision |
| 2 | CHANGELOG says "First tagged release"; no v0.1.0 tag exists anywhere | `CHANGELOG.md:7` | Critical | 1 git command |
| 3 | Python floor 5-way inconsistent; pip refuses the documented interpreter (reproduced) | `pyproject.toml:10` | High | 1 line + docs pass |
| 4 | CI red on main since 2026-09-26: wheel job (Requires-Python) + lint (418 ruff errors); no 3.13 job; unrecorded | `.github/workflows/ci.yml:17,43` | High | `ruff --fix` + matrix |
| 5 | Citation "verified" stamps fabricated DOIs/arXiv ids; 0 citations in all 56 archives; "verified before spoken" false in mechanism | `state.py:409` + `README.md:218` | High | 10 lines honest / ~150 real |
| 6 | @mention replies generated blind — the context key has zero readers (reproduced) | `agent_node.py:92` | High | ~30 lines |
| 7 | Unauthenticated remote control on the documented Feishu path: fail-open webhook + hardcoded `0.0.0.0` example | `webhook_server.py:136` + `examples/feishu_debate.py:221` | High | ~20 lines |
| 8 | Ingest channel can wedge forever, silently (no timeouts on the default long-poll transport) | `feishu_longpoll_client.py:118` | High | ~8 lines |
| 9 | Documented Feishu entrypoint runs the legacy minimax-keyed stack, contradicting "no LLM API keys needed" | `examples/feishu_debate.py:47,111` | High | ~30-60 lines |
| 10 | Wheel deps omit fastapi/uvicorn/streamlit: `pip install agents-debate` silently disables the webhook server and ships no GUI path | `pyproject.toml:26-36` | High | deps list + lock |

Findings 4, 5, and the zero-citation count were found or hardened by the lead's reproduction pass, not by fleet reading alone.

## What each role would say at the door

- **Architect:** "Decide the Python floor once and make the install true — one decision resolves pyproject, README, mypy, black, CI, and whether `pip install` can ever succeed for a stranger."
- **AI developer:** "Stop stamping `verified=True` from regex matches and wire the mention context through to the prompt. Then deny WebFetch and delimit untrusted text — the egress path is the last open door."
- **Full-stack:** "One pyproject line unblocks the install and the red wheel job. Then the stop-path error banner and the CWD-relative archives."
- **PM:** "Tag v0.1.0, decide public-or-private, repair CI, and make the boards stop contradicting git log. The gate: a stranger clones a tagged commit, installs on the documented Python, watches CI green."
- **User:** "Make the repo cloneable and the floor consistent — everything else is invisible until `git clone` succeeds. Then tell me how long a debate takes and check that claude is actually logged in."
- **Security:** "Confirm the September rotations, set DEBATE_CONTROL_TOKEN, and never expose 8080/8501 past localhost until the webhook fails closed for token-less bots and the example stops binding 0.0.0.0."
- **QA:** "The suite is real now. Add the three tests that would have caught this review's bugs: extract_resources verified semantics, the mention-context path, and a fake-claude provider lifecycle test."
- **SRE:** "Timeouts on the three bare Feishu calls, a stop_all_providers reaper on SIGTERM, a failure circuit-breaker, and an export in the abort path."

## Effort to a truthful, green v0.1.1

| Bucket | Items | Estimate |
|---|---|---|
| Release ops | tag + GitHub release; visibility decision + README audience pass; rotate-confirm (Frank) | 1-2 hours + one decision |
| Floor + CI repair | decide 3.11-or-3.13; align pyproject/README/CONTRIBUTING/Dockerfile/mypy/black/classifiers; `ruff --fix` (301 auto); CI matrix incl. 3.13; mypy job | 3-4 hours |
| Packaging truth | complete pyproject deps (fastapi/uvicorn/streamlit extras); requirements as derived lock; GUI packaging decision or README reword | 2-3 hours |
| Trust fixes | citation flag honesty (+ later link-check); mention-context wiring + resources; webhook fail-close; example bind; ingest timeouts; Feishu send-failure handling | 1 day |
| Records truth | issues board rows; HANDOFF state block; plans board; CHANGELOG Docker + recall-line corrections; LONGPOLL paths; .env.example hostname | 2 hours |
| Test debt | extract_resources tests; fake-claude provider test; mention-branch test; lint over tests/ | 4-5 hours |
| **Total** | | **~2.5-3 working days** |

## Key features left to implement (the v0.2 ask)

1. **Cross-debate memory recall, end to end** — thread `memory_context` into the ProviderAgent instruction, widen recall to cross-investigation search, wire `record_citation`/`close_investigation`, surface recalled findings in the GUI, and state the agents_memory install prerequisite. The plumbing is 60-80% present; nothing reads it today.
2. **Code-verified citations** — bounded HTTP existence checks over extracted resources, verification status in the Sources expander and exports. The claim most likely to be falsified by the first skeptical user.
3. **A conclusion worth reading by default** — data-derived summary when no flow LLM is configured; stance-aware or honestly-labeled consensus. "Topic in, conclusion out" currently ends in boilerplate.
4. **One stack on Feishu** — migrate the documented entrypoint to FeishuProviderAgent so all three interfaces run the architecture of record.

## What not to do yet

Do not start Codex provider work, the plugin API, Docker-based debates, or durable checkpoints (I-016) until the waves above land: each widens a surface that is currently either mis-described (README/install/CHANGELOG) or untested (provider, citations). The v0.2 feature list is sound; the frame it sits in is not finished.
