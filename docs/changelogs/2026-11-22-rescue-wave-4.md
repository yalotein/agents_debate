# 2026-11-22 · Rescue Wave 4: tenant store, identity, three generated faces

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md).

## What was done

- **Secrets the agents_memory way (4.6).** `config/secrets.env.example`, `scripts/gen_secrets.sh`
  and `scripts/secrets.sh` (mode-600 rule); gate tier 2 starts a throwaway Postgres and the
  agents_memory platform, provisions both and tears them down.
- **Tenant store (4.1).** `agents-debate provision` and `migrate`; schema `agents_debate` in
  agents_memory's database with roles `ad_app`, `ad_runner`, `ad_migrate`; row-level security
  through `ad_set_context` and agents_memory's membership lookup; the context cannot be forged.
- **Identity (4.2, 4.4).** Every request asks agents_memory who the caller is; membership is
  checked live; the browser cookie; sign-in, workspaces, members, invites and keys on HTTP and
  the CLI, off MCP with the reason recorded.
- **One service layer (4.3).** One function per capability in a registry; HTTP, CLI and MCP are
  generated from it; one bilingual error catalogue. `agents-debate serve` never starts a
  child process.
- **Parity (4.5).** A parity test that reads the real OpenAPI document, MCP tool list and argument
  parser against a golden file, and a behaviour test that plays one scenario through each face.
- **History (4.7).** `agents-debate import-archive` loads old archives as ended debates.
- **Review.** 13 findings: the one High, a documented trusted-proxy setting that did nothing,
  was downgraded to Medium and fixed; MCP mount, untrusted text in CLI output, an unauthenticated
  readiness probe and import permissions were fixed too.
- **Check, run by the coordinator.** `gate_local.sh --tier 2`: tests 1181 passed; tier 2
  59 passed, including member B reading A's debate, non-member C refused, B refused on every
  face right after removal with no restart, and a raw `set_config` reading zero rows. Every
  step passes except `secrets-history` (I-001).

## What was not done

- No debate runs through the new path yet: the runner, events and live rooms are Wave 5.
- Rulings F25-F31 were taken by the coordinator (design README); F28 (audit of denied access)
  and F29 (import event types) land in Wave 5, F30 in row 6.2.
