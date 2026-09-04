# 2026-09-04 · A docs-truth pass is a bug hunt, not a copy edit

Context: milestone M6 of the
[hardening plan](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md),
scoped as "make the docs match the code".

## What happened

Three of the gaps found were not documentation errors. The docs were right and
the code was wrong:

| Claim in the docs | What the code did |
|---|---|
| Agents pick support, oppose or neutral | `ProviderAgent` hardcoded `"neutral"`; the choice was collected, badged and stored, and changed nothing |
| Debaters are Claude Code sessions, never LLM API calls | `DebateOrchestrator` defaulted to `use_provider_agent=False`, so `quick_debate()` and the CLI took the API path |
| No LLM API key is required to run a debate | `check_environment()` refused to start without `OPENROUTER_API_KEY` |

Each one had been invisible because both halves looked fine in isolation. The
stance selector rendered. The orchestrator ran. The CLI printed a sensible
error. Only reading the claim and the implementation against each other showed
that the badge and the prompt disagreed.

## The lesson

When a spec and an implementation disagree, the default assumption "the doc
drifted" is a coin flip, and reaching for the doc is the cheaper edit, which
is exactly why it wins by default. Decide which side is wrong by asking what
the user was promised, then go read the code path that would have to deliver
it. A stance selector nobody reads is a worse bug than a stale sentence, and
it hides behind one.

## How to apply

In any docs-truth pass, for each claim about behaviour, find the line that
implements it before editing the sentence. If you cannot find that line in
under a minute, that is the finding. Budget the pass as code work, not prose
work: M6 was scoped as documentation and produced three behaviour commits.

## Related

- [Review lessons](2026-09-04-review-lessons.md)
- [A scanner that carries the secret](2026-09-04-a-scanner-that-carries-the-secret.md)
