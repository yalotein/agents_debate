# 2026-09-04 · Lessons from the multi-role review

Real lessons from reviewing `final-version` @ `995ce76`. Each one cost time or
would have produced a wrong finding without the check named.

## 1. A grep for the setter is not enough; grep for the clearer

The pause bug hid in plain sight because every reader saw `pause_event.set()`
and `wait_if_paused()` and assumed the pair was wired. The question that found it
was "who calls `.clear()`", and the answer was nobody. When a feature is a flag or
event, verify both edges before trusting the code comment.

## 2. Drive the graph with fakes before trusting the moderator

Two of the worst bugs (GraphRecursionError past eight rounds, round advance on
every speech) were invisible to ten reading-only reviewers and took 0.2 seconds
to expose with three fake agents and `prebuilt_agents=`. The orchestrator already
accepts prebuilt agents; use that hook for any change to `moderator_node.py`.
The harness is described in
[`../review/2026-09-04-multi-role-repo-review/24-reliability-ops.md`](../review/2026-09-04-multi-role-repo-review/24-reliability-ops.md#round-advance).

## 3. Test the wheel, not the editable install

`pip install -e .` masks a `packages = [...]` list that omits every subpackage.
`pip wheel . --no-deps` plus a zip listing is a ten-second check that would have
caught it at the first release.

## 4. Verify a lead before handing it to a fleet

The scouting lead "the `skipif` string is always truthy" was wrong: pytest
evaluates string conditions. Three reviewers filed it as High and the skeptic
pass had to downgrade all three. Run the claim once before broadcasting it.

## 5. Check the default branch, not just the working tree

The clone a stranger gets is `main`, which holds two files. Every earlier review
and plan on this repo assumed `final-version` was what the world sees.

## 6. Committed secrets hide in config that is not `.env`

`.gitignore` covers `.env`, so nobody looked at `.mcp.json` or a deployment
guide's example block. Scan all tracked files for key-shaped strings, not just
env files.

Related: [[apps/agents_debate/docs/review/2026-09-04-multi-role-repo-review/01-findings-register|2026-09-04 findings register]], [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix-from-review plan]], [[apps/agents_debate/docs/learning/2026-09-04-docs-truth-pass-finds-code-bugs|docs-truth-pass lesson]]
