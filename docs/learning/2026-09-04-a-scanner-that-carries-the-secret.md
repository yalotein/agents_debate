# 2026-09-04 · Three lessons from the hardening pass

## 1. A guard that hardcodes its fixtures becomes the leak

`scripts/scan_secrets.py` was written to catch committed credentials. Its
first self-test used the two real leaked values as fixtures, so the scanner
reintroduced into a tracked file exactly what it existed to stop, and then
flagged itself on the next run. A second copy sat in a comment explaining the
heuristic, where no pattern matched it, so the scan reported clean while the
file carried the credential.

Rule adopted: security fixtures are fabricated and assembled at runtime, never
copied from the incident. Two commits (`772af9f`, `1fe66f6`) exist only
because this was not obvious in the moment.

## 2. The same bug usually has a second home

The round counter cut debates short in `_select_next_speaker`. Fixing it made
the acceptance test pass with early termination off, which is what the test
used. The default path has early termination on, and
`_heuristic_termination_check` had its own copy of the same premature
`current_round >= max_rounds` check, so the last round still lost two of three
speakers. The test that would have caught it was the one nobody wrote, because
the fixture disabled the feature the user actually runs.

Rule adopted: when a check appears in a router, grep for the same condition
elsewhere before declaring it fixed, and write the acceptance test against
default configuration, not the configuration that makes the test simple.

## 3. A default that a caller can silently replace is not a default

`ClaudeCodeProvider` gained `DEFAULT_DISALLOWED_TOOLS` to keep Bash and Write
away from debaters. The GUI passed `disallowed_tools=[]` when web research was
enabled, which replaced the whole list and handed every debater a shell on the
most common path. The default was correct and useless.

Rule adopted: when a default matters for safety, check every caller that
passes the parameter, and have callers extend rather than replace.

Related: [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m1-m4|2026-09-04 hardening M1-M4 changelog]], [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix-from-review plan]], [[apps/agents_debate/docs/learning/2026-09-04-check-the-ref-before-you-quote-it|check-the-ref-before-you-quote-it lesson]], [[apps/agents_debate/docs/learning/2026-09-04-docs-truth-pass-finds-code-bugs|docs-truth-pass lesson]]
