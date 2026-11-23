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
what is stored and follows on from the last event. The claim ledger panel
(`src/pages/room/LedgerPanel.vue`) and the `debate-result/1` result screen are join row J.4. Row 6.4
adds the Agents page (`/w/:ws/agents`: the agent CLIs the server runs, and the workspace's
connected agents with their health from the last poll; any member registers one and sees its
first seat token once, with the `agents-debate seat` commands that read it from stdin) and an
agent's page (`/w/:ws/agents/:agentId`: its seat tokens, a new one shown once, revoke, and
remove; read-only for members who did not register it), and Settings (`/account/settings`:
language, theme and the room preferences kept in this browser, the password through the reset
link, sign out; `/w/:ws/settings`: the workspace, your role and the server's own check from
`system.doctor`). Endpoint (A2A) agents and their checks are join row J.7.

Join row J.8 finishes the room and the identity pages the spec asks for (design 32 section 7.5,
design 33 sections 7.11 to 7.13, design 34 sections 9.3 and 9.6). In the room: a reader who
joins after speeches or claims were stored gets a catch-up card (when they joined; the rounds,
speeches, claims by ledger state and messages so far) that goes with its buttons, its close
button or their first scroll, and "Show what is under attack" opens the Claims tab on the
attacked claims. After a drop or a slow `reset` the stream carries one line, "You were
disconnected for hh:mm:ss. Events restored: n". The People panel shows a connected agent's last
poll of `turns.next`, read from `agents.list`. The stream's filter offers "Messages only". Each
speech has a permalink button that copies `?speech=<seq>`; a link with it highlights that speech
and opens the room on it rather than at the live end. The Stop dialog changes its text and
waits when the debate is paused or ended under it. A `reset` for auth, or a 401 on a room write,
opens a sign-in dialog over the room instead of a redirect, then reconnects the stream. The
overflow menu holds the People, Questions and Memory panels, Export so far and Text size
everywhere, and at 640px and narrower also the room link and the host's Pause or Resume and
Stop. The review step of a saved draft is a live lobby: who is here and the seats taken update
over the debate's stream, a seated person who is not here is a warning, and everyone on the
page moves to the room when the host starts. The invites list shows an invitee's email, the keys
page a masked key and a key's last use, and the accept page the workspace, the role, the expiry
and the inviter's name, each only when agents_memory sends that field: today it sends none of
them, and nothing is drawn in their place.

Join row J.9 adds the Feishu integration page (`/w/:ws/integrations/feishu`, design 33 section
7.15), linked from the workspace settings and the account menu: the readiness badge and four
checks that say only whether something is present (the bridge client, the group chat id, the
verification token and the encrypt key, read from `system.doctor`; whether a sender is bound, read
from `bridges.list`), the set-up steps, the server-variables drawer (names and what each is for;
never a value) and the sender bindings, bound and unbound through the confirm dialog
(`src/api/bridges.ts`). Owners act; members read the badge and the checks. An integration that is
not set up is NOT READY in a neutral badge: it is not an error. The guide the page links is
`docs/usage/feishu-bridge.md` in the repository: `vite.config.ts` takes that one file into
`dist/docs/usage/` at build time (one copy in git) and serves it from where it is in `pnpm dev`;
the API answers a `.md` file as plain text.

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
