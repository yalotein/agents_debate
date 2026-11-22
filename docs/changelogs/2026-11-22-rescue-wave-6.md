# 2026-11-22 · Rescue Wave 6: the web app, Streamlit deleted

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-243 to NEW-279). Rulings F58-F64: [design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

Wave 6 ran in its own worktree beside Waves 7, 8, 9 and 10.1 and was brought onto the review
branch (`5f5e3e9`..`8320811`, merge follow-ups `cde3267`, `f996e78`).

## What was done

- **Spec rulings applied (6.0).** Design 35's rulings in designs 20 and 30 to 34; members can
  leave a workspace; `debates.list` searches topics (`q`).
- **The web app (6.1-6.4).** `web/`: Vue 3, TypeScript, Vite, Pinia, vue-i18n, Tailwind on the
  shared red tokens, Reka UI; API types generated from `/openapi.json`; served by
  `agents-debate serve` on the same origin. Pages: sign-in and the mailed-link landings,
  workspaces, members, invites, access keys, the debate list and archive, a four-step create
  flow with the question first, the result page, the live room (transcript, seats, presence,
  interventions, host controls, current speaker against its limit, next two speakers, stage
  stepper, a human seat taken from the browser, server-sent events with resume), the Agents
  page with seat tokens shown once, settings. English and Chinese, light and dark, desktop and
  phone. A `web` gate step: frozen install, type check, lint, unit tests, build, catalogue
  equality, API types matching `/openapi.json`.
- **Streamlit deleted (6.5).** `gui/`, its tests and acceptance scripts, the dependency, the
  JSON archive writes and the in-process message gateway, in the commit where the two-browser
  test passes. The Docker image now carries the API and the web app.
- **Review.** 7 findings, no High: late answers after a room switch, a quadratic link pattern
  on untrusted text, control characters in agent names, a stop that could not kill a running
  CLI, all fixed.
- **Check, run by the coordinator** on the review branch (`f996e78`): `gate_local.sh --tier 2`
  web PASS; tier 2 119 passed, including `tests/web/test_two_browsers_live.py` (two members in
  two browsers open one room; a comment typed in one appears in the other in order; a reload
  resumes from the last event; contrast and keyboard walk; 176 screenshots, every page in en
  and zh, light and dark, 1440 and 390 wide, kept outside the repository); tier 1 2 failed,
  both NEW-178 (row 8.1); `secrets-history` (I-001).

## What was not done

- The `debate-result/1` screen, the ledger panel, human duties from the browser (F53), the
  Memory tab, A2A agent pages, the Feishu integrations page, invites sent to me (F59) and the
  other spec parts listed in NEW-278: the join row after Wave 8.
- The room shows account ids where a name belongs (NEW-277); backend leftovers NEW-252 to
  NEW-260: join row.
- The owner has not yet looked at the frontend spec (row 6.0): asked on the pull request.
