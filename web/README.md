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
the workspace switcher, members and invites, and access keys. Debates, the room and the result
arrive with plan rows 6.2 to 6.4; until then `/w/:ws` opens Members.

Rules the checks hold:

- The server is called only from `src/api/` (`client.ts` sends `X-AD-Client: web` and `X-AD-Lang`,
  converts snake_case and camelCase, and turns the error envelope into `ApiError`); ESLint refuses
  `fetch`, `EventSource` and `XMLHttpRequest` anywhere else. The session is the HttpOnly
  `ad_session` cookie; no script reads a token.
- Colours live only in `src/styles/tokens.css` (a copy of the design token sheet with the font
  stacks of design 40); `tests/test_web_tokens.py` runs the design's contrast script on them and a
  unit test refuses a colour value in any other file. No emoji; icons come from `src/ui/meaning.ts`.
- Every string is in `src/locales/en.json` and `zh.json`; `pnpm -C web test:locales` fails when the
  key sets, placeholders or glossary words differ, or when the code uses a missing key.
- `v-html` is refused: untrusted text reaches HTML only through the one renderer that row 6.2 adds.
