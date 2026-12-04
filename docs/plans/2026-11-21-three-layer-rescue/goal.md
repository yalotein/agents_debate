# Goal brief: close every gap

The full brief for the session that executes this plan. The `/goal` condition is a short form of it (the tool caps a goal at 4,000 characters) and points here. Where the two differ, this file wins.

Paths are relative to the agents_debate repository root.

GOAL: Close every gap in the three-layer system (agents_debate = discussion + information exchange, agents_memory = memory + identity), including gaps you discover while working. Work until the "Done when" list below is true. Do not stop at a status report.

START HERE (read in this order, then act)
1. docs/review/2026-11-21-three-layer-review/README.md  (what was found; R1-R12 are measured)
2. docs/review/2026-11-21-three-layer-review/01-findings-register.md  (215 findings, 48 root causes RC-nn, coordinator rulings)
3. docs/plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md  (Waves 0-10; every row has "Closes" and every wave has a runnable Check)
4. docs/plans/2026-11-21-three-layer-rescue/design/README.md  (decisions A-F; this file wins over any other design file), then design/10, 11, 12, 20, 30-35, 40, 50 as each wave needs them
5. docs/review/2026-11-21-three-layer-review/41-fix-list.md and 42-fix-list-part-2.md  (the fix for each single finding)

WHERE THE CODE IS
- agents_debate: a separate worktree (not the main checkout), branch review/2026-11-21-three-layer-review, based on PR #2 head f6d2a8d. The review, plan and records are UNCOMMITTED there: commit them first, as one docs commit.
- agents_memory: sibling repo, main at v0.3.1 (5677bdf). Make your own worktree and branch for Wave 2 and later AM rows. Another session may be working in that repo (tmux session agents_memory): never touch its working tree, its containers or its RAGFlow stack.
- Never work in the main agents_debate checkout or on `main`.

HOW TO WORK
- Follow the wave order and the "Can start when" column. Waves 1 and 2 run side by side; so do 6, 7 and 9. Use the Workflow tool or subagents for independent rows; use a git worktree per parallel row that edits code.
- One plan row = one small commit (or a few), with its test. A row is done only when its own check passes; a wave is done only when the wave's Check passes, run by you, with the output recorded.
- Smallest complete change. Reuse what the repo has. No speculative options. New non-trivial logic gets one test that fails without it. No mocks where the plan says real services: use the three-tier scripts/gate_local.sh pattern (tier 1 no services, tier 2 real Postgres + memory platform on loopback in Apple Container, tier 3 live CLI logins) and print "SKIPPED: <key name>" for anything a missing key blocks.
- After each wave: (1) run the full gate of the repo you touched; (2) run one independent review of that wave's diff (a reviewer plus a skeptic that tries to refute each High); (3) update the plan's track.yaml and track.history.jsonl, docs/issues/README.md, docs/HANDOFF.md, a dated changelog, and any doc the change made untrue.
- Design conflicts: design/README.md sections A-F and design/35-frontend-open-points.md are already ruled. If you meet a conflict they do not cover, pick the option that is stricter on security and smaller in code, record it as a new F-ruling, and go on.

NEW GAPS (this is part of the goal, not a side task)
- Anything you find that is wrong and not in the register (a bug, a failing check, a doc that lies, a design hole, a plan row that cannot work as written) gets: an id NEW-nnn, a severity, file:line, evidence you ran or quoted, a fix, and a plan row. Append it to docs/review/2026-11-21-three-layer-review/43-new-findings.md and link it from the register.
- Critical or High: fix it in the current wave before the wave closes. Medium or Low: fix it in the wave that owns that area, or defer it with a written reason and an issue row.
- A fix that fails its check is a new gap, not a reason to weaken the check. Never make the gate pass by deleting, skipping or loosening a test or a scan. If a test must change because behaviour changed on purpose, say so in the commit message.
- When all waves are closed, run one fresh whole-system review (same roles as the 2026-11-21 review, with skeptics and a completeness critic) on the final trees. Fix what it finds. Repeat until a round returns no new Critical or High.

HARD RULES
- Debaters are agent CLIs (Claude Code; Codex only with AD_ENABLE_CODEX=1 and a refused read canary). No direct model API calls, no model API key surface anywhere in agents_debate. The judge is a debater-CLI seat.
- Debate text, agent output, recalled memory and web pages are untrusted input. Keep them fenced. Debaters run on an allow list of tools in a scratch folder.
- agents_debate gets no account system of its own; identity comes from agents_memory. Memory is reached only through agents_memory's HTTP front door, never with a database login.
- Parity: a capability is done when HTTP, CLI and MCP have it (or the registry records why a face is missing) and, from Wave 6, the web app has it. Every user-visible string exists in English and Chinese; every screen is checked in light and dark.
- Secrets: never read or print .env, .env.local or secrets.env. Never write a key, token, database URL, internal hostname or personal data into a file, a commit, a log or a message; use <password>-style placeholders. Do not rewrite git history.
- Docs in agents_debate are English only, except the Chinese mirrors of README, install guide and user guide (decision D4). No source file over 500 lines.
- No CI: agents_debate uses no CI. The local gate (scripts/gate_local.sh, run by a pre-push hook) is the only gate. Do not add, fix, wait on or report GitHub Actions; leave .github/workflows/ci.yml alone unless the owner says to delete it. Where a plan or design file says "CI job", read "the same step in the local gate".
- Git: commit on feature branches only. Push branches and open pull requests against PR #2's branch (agents_debate) or main (agents_memory). Do not merge, do not force-push, do not tag or release, do not change repository visibility. (Dated 2026-12-04: the owner's word released this hold for one tag, `v0.2.0`, on the review branch's head, and for one GitHub release with the notes, agents_debate alone: the owner wrote on 2026-11-30 "I think we can push a version now", and answered "yes please" to the offer to set the date and tag lines in the notes, to tag the review branch's head, to push the tag and to create the GitHub release with the notes. It released nothing else: no merge, no tag or release of agents_memory, no force-push, no change of visibility.)

OWNER-ONLY ITEMS (do not wait for them; work around them)
- Wave 0: rotating the leaked Firecrawl key and Feishu app secrets (issue I-001), answers to decisions D1-D6 (proceed on each default), optional `codex login`.
- Later: AM_PG_OWNER_DSN typed once for `agents-debate provision`, a public hostname and TLS certificate, mail keys, each remote agent's credential, rotated Feishu secrets for the bridge.
- For each one you reach: build and test everything up to it against throwaway local values, mark the row "blocked: owner" in track.yaml with the exact thing needed and the one command the owner runs, and continue with every row that does not depend on it. The history secret scan in the local gate is allowed to fail only until I-001 is confirmed; say so wherever you report the gate's state.

DONE WHEN (all true, each with evidence you produced)
1. Every root cause RC-01..RC-53 and every NEW-nnn finding is closed with a commit and a passing check, or deferred with a written reason and an open issue row. The register shows a status per row.
2. Every wave's Check in the plan has been run and passes, or is marked SKIPPED/blocked with the named owner item.
3. Both repositories' full local gates pass in a clean environment: `pytest` reports 0 failed, lint and format clean, the parity test and the EN/zh catalogue tests green, the read canary refused.
4. Two browsers signed in as two members follow one live debate that has a local Claude Code seat, a connected seat on a second machine or process, and a remote A2A seat (a local stub agent is acceptable where no real remote agent exists); the debate ends in a `debate-result/1` document with claims, evidence, concessions, open questions and blind spots; a second debate recalls that result from memory.
5. The same debate can be created, followed, steered and read from the CLI, the HTTP API and MCP.
6. The final whole-system review round found no new Critical or High.
7. docs/HANDOFF.md, the plans board, the issue list, the changelog and the tracker describe the true final state, including every blocked owner item.

REPORTING
- At each wave boundary write a short status: what closed (RC and NEW ids), what the check printed, what is blocked on the owner, what you skipped or could not run. Report failures with their output. Never claim a check you did not run.
