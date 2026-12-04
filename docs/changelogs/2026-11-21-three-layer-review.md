# 2026-11-21 · Three-layer review and rescue plan

## What was done

- Reviewed the whole system against its purpose statement: agents_debate at
  `f6d2a8d` (PR #2 over `main` `981a27c`) and agents_memory at `5677bdf`
  (`main`, v0.3.1). Seventeen reviewers under one schema, one skeptic per
  reviewer, three critics.
- Built and ran both services locally (Postgres in a container on loopback, the
  memory platform, its web gateway, the debate GUI) with throwaway accounts.
- Reproduced twelve results by running code (R1 to R12 in the review README).
  Three settle the worst claims: a debater started with the product's flags read
  a file outside its scratch folder, and the allow-list flags stopped it; the
  memory gateway forwards six denied routes when `?` or `#` is encoded; the
  fourth human interruption ends a debate with no conclusion.
- Wrote the report folder
  [`docs/review/2026-11-21-three-layer-review/`](../review/2026-11-21-three-layer-review/README.md):
  index, executive summary, register (215 findings in 48 root causes, with the
  coordinator's rulings), 17 role files, the critic file, the remediation plan
  and a fix list for every finding.
- Wrote the plan folder
  [`docs/plans/2026-11-21-three-layer-rescue/`](../plans/2026-11-21-three-layer-rescue/README.md):
  eleven waves, each with what it closes and a runnable check; the target design
  (architecture, discussion protocol and remote agents, security and the memory
  contract, interfaces and parity, a frontend spec in five files with a token
  sheet and a contrast script, the frontend's open points with a ruling for each,
  bilingual rules, keys and secrets); the tracker.
- Three architects each wrote a full target design; three judges scored them and
  all chose the same base: the debate product becomes a tenant of the memory
  platform.
- Checked the plan against the register: four readers compared all 215 findings
  with the plan rows meant to cover them and found 31 gaps (a fix no row named).
  Each gap was closed by extending a row or adding one (6.0, 10.6, 10.7).
- Records: issues I-028 to I-038 opened and mapped to root causes; I-001 and
  I-025 corrected; plans board, review index, docs index and handoff updated.

## What was not done

- No code, test, config or CI change in either repository. The review is
  read-only; fixes belong to the plan's waves.
- Nothing was committed or pushed. The files sit uncommitted on the local branch
  `review/2026-11-21-three-layer-review`.
- Credential rotation (I-001) is still the owner's and cannot be verified from
  the source tree.
- Not run: the Codex provider (CLI not logged in on the review host), live
  Feishu, a live RAGFlow index, real mail, the Docker image and the systemd unit
  of agents_debate, and any test with two people in one debate.
- Medium and Low findings were not sent to a skeptic.
- The design documents were written by agents from one decision record and
  checked by one editor; the coordinator spot-checked them, not line by line.

## Verdict

Mean 4.85 / 10 (4.5 after the critic's corrections). The memory layer is sound
(6.0 on its own). The discussion layer runs but produces a transcript, not a
vetted result. The information exchange layer does not exist. Three Criticals:
credentials still in git history, a debater sandbox that leaks, and a debate
that dies on the fourth interruption. Start at Wave 0, row one.
