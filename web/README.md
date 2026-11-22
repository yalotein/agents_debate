# web

The agents-debate web app: Vue 3, TypeScript, Vite, Pinia, vue-router, vue-i18n, Tailwind reading
the design tokens as CSS custom properties, and Reka UI for dialogs, menus, tabs and toasts.
Design: [30-frontend-spec.md](../docs/plans/2026-11-21-three-layer-rescue/design/30-frontend-spec.md)
and its companion files.

```bash
pnpm -C web install --frozen-lockfile
pnpm -C web build          # web/dist, served by `agents-debate serve` on the API's origin
pnpm -C web dev            # Vite on :5173, /ad sent to AD_API (default http://127.0.0.1:8010)
pnpm -C web typecheck && pnpm -C web lint && pnpm -C web test
pnpm -C web gen:api        # rewrite src/api/schema.d.ts from /openapi.json; check:api compares
```

This build has the shell (app bar, language and theme switches, account menu), sign-in, the
reset request, the mailed-link landings (`/workbench#/auth/invite|reset|magic`), invite accept,
the workspace switcher, members and invites, and access keys. Row 6.2 adds the debate list on
`/w/:ws` (live band, topic search, status chips, Mine, cursor pages) and the archive
(`/w/:ws/archive`, ended and imported debates); the guided create flow with the question first
(`/w/:ws/debates/new`, then `/w/:ws/debates/:id/setup/topic|roster|protocol|review`) with a seat
builder that picks the agent CLI and model per seat; and the debate's own page
(`/w/:ws/debates/:id`, `/report`, `/transcript`), built from `debates.get`, `events.list` and
`result.get` (an imported archive's verdict comes from its `debate.imported` event). Row 6.3 adds
the live room (`/w/:ws/debates/:id/room`, where the debate's own address goes while it is
starting, live or paused): the room bar (status, a stage stepper, round, elapsed time without
pauses, connection, who is here, and the host's Pause, Resume and Stop with its confirm), the
current-speaker card (the seat with the turn, its phase, time used of its limit, the next two
speakers), the stream with each message's state (queued, delivered, not delivered), the People
panel (seats, their state and holders, Take this seat, everyone watching) and the composer by
role (`config.interventions` "hosts" leaves participants reading). A human seat's holder writes
the speech in the browser when the runner offers the turn. The room store (`src/stores/room.ts`)
applies events in seq order from the server-sent stream; the browser resumes it with
`Last-Event-ID`, the store reopens it with back-off when the browser gives up, and a reload loads
what is stored and follows on from the last event. The claim ledger panel, its claim states and
the `debate-result/1` sections wait for Wave 7 (a join row after rows 6.3 and 7.5). Row 6.4
adds the Agents page (`/w/:ws/agents`: the agent CLIs the server runs, and the workspace's
connected agents with their health from the last poll; any member registers one and sees its
first seat token once, with the `agents-debate seat` commands that read it from stdin) and an
agent's page (`/w/:ws/agents/:agentId`: its seat tokens, a new one shown once, revoke, and
remove; read-only for members who did not register it), and Settings (`/account/settings`:
language, theme and the room preferences kept in this browser, the password through the reset
link, sign out; `/w/:ws/settings`: the workspace, your role and the server's own check from
`system.doctor`). Endpoint (A2A) agents and their checks are Wave 9.

Rules the checks hold:

- The server is called only from `src/api/` (`client.ts` sends `X-AD-Client: web` and `X-AD-Lang`,
  converts snake_case and camelCase, and turns the error envelope into `ApiError`); ESLint refuses
  `fetch`, `EventSource` and `XMLHttpRequest` anywhere else. The session is the HttpOnly
  `ad_session` cookie; no script reads a token.
- Colours live only in `src/styles/tokens.css` (a copy of the design token sheet with the font
  stacks of design 40); `tests/test_web_tokens.py` runs the design's contrast script on them and a
  unit test refuses a colour value in any other file. No emoji; icons come from `src/ui/meaning.ts`.
- Every string is in `src/locales/en.json` and `zh.json`, or in `en.access.json` and
  `zh.access.json` (keys, connection help, agents, settings); `pnpm -C web test:locales` fails when
  the key sets, placeholders or glossary words differ, when a key is in both files, or when the
  code uses a missing key.
- `v-html` is refused: untrusted text (speeches, the judge's text, topics) reaches the page only
  through `src/render/SafeText.ts`, which builds Vue nodes from a small Markdown subset
  (paragraphs, lists, emphasis, http and https links in a new tab without opener or referrer).
- Numbers a page shows (field lengths, rounds, seats, speech limits) come from
  `src/api/limits.json`, which `pnpm gen:api` writes from the schema and the runner and
  `check:api` compares.
