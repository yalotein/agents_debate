# Three-layer review (2026-11-21)

> Time-bound snapshot. Findings describe the two repositories at the commits named
> below. Re-check security and deployment claims against the present source before
> acting on them. Evidence that names a host or an account is kept outside the repository.

A review of the whole system against its stated purpose: invoke different user agents,
connect them through agent-to-agent communication, and reach a vetted understanding of
a topic through adversarial debate, on three layers (memory, discussion, information
exchange).

| | Repository | Reviewed at | Layer |
|---|---|---|---|
| `AD/` | agents_debate | `f6d2a8d`, branch `codex/sync-local-updates-2026-11-14` (PR #2 over `main` `981a27c`) | discussion; information exchange (no code yet) |
| `AM/` | agents_memory | `5677bdf`, `main`, v0.3.1 | memory |

Seventeen reviewers each read the real trees with one finding schema. A separate
skeptic re-checked every High and Critical finding. Three critics then looked for what
the review missed. The coordinator built both services locally (Postgres in a
container on loopback, the memory platform, its web gateway, the debate GUI), ran two
real debates, and reproduced the worst findings by running code.

> **Bottom line:** each repository works alone on its happy path, and the memory layer
> is solid. The three-layer system the purpose describes does not exist yet. The
> information exchange layer has no code: no remote agent, and no second person, can
> take part in a debate. The discussion layer produces a transcript, not a vetted
> result: with no model key (the intended setup) the conclusion is a template, and
> that template is stored in memory as decided. The one seam that exists, debate to
> memory, is refused at documented defaults and reports only "Failed to connect".
> Three defects need action before anything else: credentials still in git history, a
> debater that can read files outside its sandbox, and a debate that dies on the
> fourth human interruption. The way out is not a rewrite of both: make the debate
> product a tenant of the memory platform, which already has accounts, sessions,
> teams, keys and row-level security.

## Findings at a glance

**215 findings in 48 root causes.** By root cause: **3 Critical · 22 High · 23 Medium.**
By finding, after verdicts and rulings: 6 Critical · 55 High · 132 Medium · 22 Low.
83 High and Critical claims went through a skeptic: **45 confirmed, 38 downgraded, 0 refuted.**
The coordinator then raised or merged 18 findings where a measurement or a same-line
duplicate disagreed with a verdict; each is listed with its reason in the
[register](01-findings-register.md#coordinator-rulings).

Mean score **4.85 / 10** across seventeen roles; **4.5** after the consistency critic's
corrections. The memory repository alone averages 6.0, the debate repository and the
cross-repository roles 4.4.

| Aspect | File | Score | Highlights |
|---|---|:---:|---|
| Executive summary | [00-executive-summary.md](00-executive-summary.md) | 4.85 | Verdict per layer, top ten, effort, what to leave alone |
| Findings register | [01-findings-register.md](01-findings-register.md) | n/a | 48 root causes, coordinator rulings, all 215 findings |
| Purpose architect | [10-purpose-architect.md](10-purpose-architect.md) | 4.4 | Two of three layers exist; the exchange layer has no owner |
| User journey | [11-user-journey.md](11-user-journey.md) | 4.4 | Every journey that carries the purpose breaks at a named step |
| Attacker and chaos engineer | [12-adversarial.md](12-adversarial.md) | 4.6 | The joins break: memory identity, sandbox block list, Feishu door |
| Discussion layer | [13-discussion-protocol.md](13-discussion-protocol.md) | 4.6 | Speeches are free text; nothing forces an answer to an attack |
| Information exchange layer | [14-information-exchange.md](14-information-exchange.md) | 3.6 | Four separate message paths, no shared shape, no remote seat |
| Memory layer fit | [15-memory-fit.md](15-memory-fit.md) | 4.0 | A sound store that does not yet serve debates |
| Bilingual user | [16-i18n-bilingual.md](16-i18n-bilingual.md) | 5.2 | AM close to bilingual; AD bilingual only in GUI labels |
| Debate interfaces | [20-debate-interfaces.md](20-debate-interfaces.md) | 3.6 | No HTTP API, no MCP, a CLI that exits 0 on a typo |
| Memory interfaces | [21-memory-interfaces.md](21-memory-interfaces.md) | 6.3 | 26 tools generated from one registry; parity stops there |
| Debate GUI look and flow | [22-debate-ui-ux.md](22-debate-ui-ux.md) | 3.0 | One person, one tab; stock Streamlit; a transcript as the result |
| Memory Workbench look and flow | [23-memory-ui-ux.md](23-memory-ui-ux.md) | 4.6 | Honest and bilingual; hides the evidence; far from the house look |
| Debate code quality | [24-debate-code-quality.md](24-debate-code-quality.md) | 4.8 | A dead CLI yields a "completed" debate; the GUI has its own run loop |
| Memory code quality | [25-memory-code-quality.md](25-memory-code-quality.md) | 6.3 | Careful SQL; one shared rate limit; recall reads the oldest rows |
| Debate security | [26-debate-security.md](26-debate-security.md) | 5.4 | Outer doors good; the debater sandbox is the weak wall |
| Memory security | [27-memory-security.md](27-memory-security.md) | 6.6 | Deny-by-default gateway, bypassed by one encoded character |
| Debate testing and reliability | [28-debate-testing-reliability.md](28-debate-testing-reliability.md) | 4.8 | Branch is red; interruptions and the GUI path are untested |
| Memory testing and operations | [29-memory-testing-ops.md](29-memory-testing-ops.md) | 6.2 | Strong gate; retention, restore and rate-limit settings fail quietly |
| Completeness critic | [30-completeness-critic.md](30-completeness-critic.md) | n/a | Eight missed findings, nine score corrections, twelve fix conflicts |
| Remediation plan | [40-remediation-plan.md](40-remediation-plan.md) | n/a | Root causes by wave; what is not in scope yet |
| Fix list | [41-fix-list.md](41-fix-list.md), [part 2](42-fix-list-part-2.md) | n/a | Every finding with its fix, file and size |

The full plan, with the target design, is in
[docs/plans/2026-11-21-three-layer-rescue](../../plans/2026-11-21-three-layer-rescue/README.md).

## The three Criticals

1. **Credentials are still in git history and rotation was never confirmed** (RC-01).
   One key in `AD/.mcp.json` and two app secrets in `AD/docs/DEPLOYMENT.md`, in old
   commits. Open as issue I-001 since 2026-09-04. Values are not printed here. The CI
   `secrets` job fails on them and cannot pass until they are rotated and the dead
   blobs are listed in a reviewed baseline.
2. **A debater can read files outside its scratch folder** (RC-07, measured, R10).
   The sandbox is a block list of seven tool names; search tools and the operator's
   own plug-ins and settings stay loaded. Debate text is untrusted input. The fix is
   three command-line flags that turn the block list into an allow list; the same
   probe was refused with them.
3. **The fourth human interruption ends a debate** (RC-02, measured, R12). The graph
   step budget counts speeches only. In the GUI nothing is saved when it happens.

## Bugs reproduced by running the code

Commands ran in clean virtual environments of the two trees, against a throwaway
Postgres and throwaway accounts. `claude` is Claude Code CLI 2.1.329.

| # | What was run | Result |
|---|---|---|
| R1 | AD: `uv sync --all-extras --frozen`, then `pytest tests` | **24 failed, 979 passed.** CI on PR #2: `test`, `secrets` and `container-audit` fail. `main` red since 2026-11-02 |
| R2 | AM: `scripts/gate_local.sh`, fast and with a database | **Pass.** 1,060 database tests, 14 end-to-end, 90% coverage. Image step not run |
| R3 | A debate with the documented memory defaults (tenant `agents_debate`, user `debate_system`) | Memory off; the only message is "Failed to connect". Real cause: row-level security refuses the scope. The `memory` extra also lacks SQLAlchemy |
| R4 | Two real debates (2 debaters, 1 round, no model key), memory identity fixed by hand | Conclusion is a template with "no decision recommendation was synthesized"; it is stored under `decided`; a whole speech is under `still_open`; the running debate recalls its own claims as "prior debate". Cross-debate recall works |
| R5 | `agents-debate --quik "topic" --rounds 1 < /dev/null` | Exit 0, nothing ran |
| R6 | Control server alone: `POST /api/control/stop`, `/pause`, `/resume` | 200 with no debate running; the stop flag stays set. No route creates, lists, reads or joins a debate |
| R7 | AM platform at default limits: 30 fast `GET /health` | The 30th returns 429. The web gateway refuses to start without a built RAGFlow frontend |
| R8 | AD GUI in a browser, English and Chinese, light and dark, desktop and phone width | No sign-in, no rooms; one browser session owns one debate. With the memory DSN set, Start cannot start a debate |
| R9 | `git diff main...` on `tests/test_claude_code_provider.py` | PR #2 turned web search on by default and changed the test that pinned opt-in |
| R10 | A real debater with the product's flags, told to search a folder outside its scratch folder for a marker | **It printed the marker.** With `--tools WebSearch --strict-mcp-config --setting-sources ""` it could not |
| R11 | AM gateway in process with fake upstreams: six denied routes with an encoded `?` or `#` | Plain forms answer 403. Encoded forms are forwarded with the workspace token |
| R12 | The real debate graph with fake agents, 3 agents, 5 rounds, N interruptions | 0 or 3: fine. 4, 5 or 8: `success False`, no judge message. Three comments sent during a speech: none reach the transcript |

Not run: the Codex provider (the CLI was not logged in on the review host), live
Feishu, a live RAGFlow index, real mail, the AD Docker image and systemd unit, and any
test with two people in one debate (the product has no way to do it).

## Methodology

1. **Scope.** Branches were enumerated in both repositories. The product is PR #2 in
   AD and `main` in AM. Thirteen leads were written and the cheap ones run first.
2. **Fan out.** Seventeen reviewers in parallel: seven roles across both repositories
   (purpose architect, user journey, attacker, discussion layer, information exchange
   layer, memory fit, bilingual user) and ten dimension specialists, five per
   repository (interfaces, GUI, code quality, security, testing and operations). One
   schema: at most twelve findings, each with `file:line`, a quote, a fix and a size.
3. **Refute.** Seventeen skeptics, one per reviewer, told to refute by default and
   given the coordinator's measurements. 45 confirmed, 38 downgraded, none refuted.
4. **Reproduce.** The coordinator ran R1 to R12 above. Three results (R10, R11, R12)
   were run after the reviewers finished, to settle their worst claims.
5. **Critics.** Three critics (coverage, documents against code, consistency) found
   eight more defects, nine scores that disagree with their own findings and twelve
   pairs of fixes that cannot both be done. The plan settles each conflict.
6. **Design.** Three architects each wrote a full target design from a different
   starting point; three judges scored them. All three judges chose the same base.
   The result is in the rescue plan's `design/` folder.
7. **Redact.** Key-shaped strings, hostnames, account ids and local paths were
   scanned for and removed before writing.

`<review-scratch>` in the role files is the coordinator's working folder outside the
repository, where probe scripts and logs were kept; it is not part of this record.

Limits: Medium and Low findings were not sent to a skeptic. Scores are the reviewers'
own on one 0 to 10 scale; the critic's corrections are in file 30.

## Reading order

1. [00-executive-summary.md](00-executive-summary.md): five minutes.
2. [01-findings-register.md](01-findings-register.md), the root-cause table only.
3. The [rescue plan](../../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md), waves 0 to 2.
4. The role file for the layer you own.
5. [30-completeness-critic.md](30-completeness-critic.md) before trusting any score.

## Related

- Earlier reviews of AD: [2026-10-04](../2026-10-04-multi-role-repo-review/README.md), [2026-09-04](../2026-09-04-multi-role-repo-review/README.md)
- [Issues](../../issues/README.md) I-028 onward were opened by this review
- [Changelog entry](../../changelogs/2026-11-21-three-layer-review.md)
