# 30 · Completeness Critic

**Lens:** what the nine roles and five specialists missed, contradictions between README and code that nobody filed, and whether each role's score matches its own findings.
**Method:** one agent read every review's bottom line and finding list plus the 62 verifier verdicts, then re-spot-checked the tree. The reviewer of record added the two reproduction findings at the end.

---

## Dimension advertised but not reviewed

The README (lines 222-224, mirrored in README_zh:226) advertises `pytest`,
`ruff check agents_debate/`, and `black agents_debate/ gui/` as the project gate.
No role ran the lint half. On `final-version`:

```
ruff check agents_debate/   -> 8 errors (3 bare except, 5 E402 in cli.py)
black --check agents_debate/ gui/ -> 2 files would be reformatted (orchestrator.py, gui/app.py)
pytest tests/test_basic.py tests/test_memory_integration.py -> 20 passed, 1 skipped
pytest tests/               -> 1 failed, 21 passed, 1 skipped
```

Secondary gap: nobody checked `docs/api.md`, which repeats the README's failing
`from agents_debate import ... TerminationConfig` (line 10) and advertises
consensus and convergence thresholds that no code reads (lines 27, 39).

## README versus code contradictions missed by all roles

- `README.md:62` marks the structured argumentation contract (conclusion, then
  reasons, then round-and-evidence tags) as "enforced". It is prompt text at
  `provider_agent.py:146-154`; no parser, validator, or export field checks it.
- `README.md:64` promises a "judged conclusion + consensus score". On the
  advertised no-key path (`README.md:106`) the judge raises
  `No flow-control LLM configured` (`judge_node.py:75`) and emits a fixed
  template; consensus is the constant 0.5 from `moderator_node.py:470`, shown as
  "Consensus 50%" in `gui/app.py:1298`. The feature reviewer noted the unused
  thresholds; nobody noted the constant surfacing as a product metric.
- `README.md:99` says "data never leaves your server". Debaters are Claude Code
  sessions against Anthropic's cloud, and the MiniMax default in `utils/llm.py:212`
  is a third-party proxy. Security flagged the proxy, not the claim.

## Score consistency

| Role | Reported | Own High+ count | Consistent? |
|---|---|---|---|
| project-manager | 35 / 100 | 8 | Yes, once normalised to 3.5 |
| feature-implementation | 46 / 100 | 8 | Slightly generous for 1 Critical + 7 High; kept |
| code-quality | 5 / 10 | 6 | Equal to architect (5) while carrying tests, license, and Docker Highs the architect did not weigh; defensible because the architect also weighed packaging at 2 |
| security | 3 / 10 | 6 | Yes |
| testing | 3 / 10 | 5 | Yes |

Two reviewers used a 0–100 scale and eight used 0–10. The README normalises all
to 0–10; the per-role files show both numbers.

## Lead verification summary

Fifteen leads were handed to the fleet. Fourteen were confirmed by at least one
reviewer and the skeptic pass. One was refuted: the `skipif` string condition is
valid pytest, and the verifier reproduced `1 passed` with the key set. Three
role files that had filed it carry a **[Correction]** marker.

## Missed findings added by this pass

| ID | Severity | file:line | Claim |
|---|---|---|---|
| CC-01 | Medium | `README.md:222` | Advertised ruff/black gate fails (8 ruff errors, 2 black reformats) |
| CC-02 | Medium | `README.md:62` | "Enforced" argumentation contract is prompt-only |
| CC-03 | Medium | `moderator_node.py:470` | No-key default yields template conclusion and hardcoded 0.5 consensus |
| CC-04 | Low | `README.md:99` | "Data never leaves your server" is false |
| CC-05 | Low | `docs/api.md:10` | API doc repeats the broken root import and dead threshold claims |

## Added by the reviewer of record during reproduction

These two were not reported by any of the ten reviewers. Both came out of driving
the real compiled graph with fake agents (no CLI, no API key, 0.2 s per run).

| ID | Severity | file:line | Claim |
|---|---|---|---|
| RR-01 | High | `moderator_node.py:281-296` | Round advances on every speech after the opening round. The check counts distinct AGENT senders in the last `len(agent_order)` messages, which straddles the previous round's tail. With 3 agents, 5 rounds, early stop off: 8 speeches, not 15; A0 speaks twice, A1 and A2 three times; rounds 2, 3, and 5 have one speaker each. See [24-reliability-ops.md](24-reliability-ops.md#round-advance). |
| RR-02 | High | `moderator_node.py:330-348` | The five-stage ladder ends at CLOSING → CONCLUDED regardless of `max_rounds`, and `_advance_stage` increments the round on stage change. A user who sets 20 rounds gets a debate that concludes on the round the ladder runs out. Registered as H-04. |

RR-01 and RR-02 compound H-02 (GraphRecursionError): the user sets 20 rounds, the
graph either crashes at step 25 or the ladder ends early, and in neither case
does the transcript contain the rounds that were configured.

## What this pass could not cover

- Live Feishu behaviour (no bots configured in the review environment).
- A real Claude Code debate end to end (would spend paid sessions; the GUI
  path was reviewed by reading, not by running).
- agents_memory writes against a live Postgres (the hermetic tests cover only
  degradation).
