# 35 · Frontend spec: open points and their rulings

Parts: [30](30-frontend-spec.md) · [31](31-frontend-tokens-and-rules.md) · [32](32-frontend-pages-core.md) · [33](33-frontend-pages-more.md) · [34](34-frontend-components-live-parity.md)

The frontend spec (files 30 to 34) was merged from two specs written before files 10, 11,
12, 20, 40 and 50 existed. A consistency pass then aligned every name. It could not
align the points below without redrawing a page or adding a capability, so they were
left in the pages and are ruled on here. **Plan row 6.0 applies these rulings to files
20 and 30 to 34 before a screen is built.** Until then, where a page disagrees with a
ruling, the ruling wins.

## A. Where the pages disagree with another design file

| # | Point | Pages say | Ruling | Authority |
|---|---|---|---|---|
| A1 | Claim states | untested, attacked, defended, conceded, unanswered | The data has five states: `open`, `contested`, `conceded`, `agreed`, `unanswered`. "Attacked" and "defended" become a sub-label of `contested`, derived from who made the last reply. `agreed` gets its own word, icon and border in the token sheet | [11](11-discussion-protocol-and-remote-agents.md) section 4 |
| A2 | Role and stance words | "moderator" (主持人) for the person who runs a room; FOR / AGAINST (正方 / 反方) | The person is the **host** (房主). "Moderator" names the engine only. Stances read support / oppose (支持 / 反对) | [40](40-i18n.md) section 8 |
| A3 | Stages in the create flow | tick boxes | Stages follow from the round count. The step shows them read-only | [11](11-discussion-protocol-and-remote-agents.md) section 5 |
| A4 | The example debate in the wireframes | a rebuttal in round 1 | Redraw to protocol v2: blind openings, then cross-examination, rebuttal, closing | [11](11-discussion-protocol-and-remote-agents.md) section 5 |
| A5 | Speaker order | a "Fixed or Shuffle" control | The first speaker rotates each round. The control is removed | [11](11-discussion-protocol-and-remote-agents.md) section 5 |
| A6 | Debate language | two radio buttons | A select with "Auto" first, then English, 中文 | [40](40-i18n.md) section 2.2 |
| A7 | Create flow | four guided steps, no engine settings page | The four guided steps stand, with the question first. Per-seat rules sit behind an "Advanced" panel. No engine settings page is needed: the new product has no model key field | this file; DUI-11 |
| A8 | Turn strip | the next speaker | The next two speakers | plan row 6.3 |
| A9 | Limits printed in wireframes | topic 300, brief 10,000 characters; agent speech 300 s, human turn 10 min | Topic 2,000, brief 20,000; local agent speech 180 s, connected and remote 300 s, human 900 s | [10](10-target-architecture.md) section on limits |
| A10 | Chinese label type | 12/16, weight 600, 1px letter spacing | Same size and weight as the English label, no letter spacing; the font stack of file 40 | [40](40-i18n.md) section 10 |
| A11 | Feishu page | "at least 2 bots are needed" | No minimum. The bridge is one API client | [12](12-security-and-memory-contract.md) section 7 |
| A12 | Evidence states | cited, reachable, grounded | Add a display for `contradicted` and for "not checked" | [11](11-discussion-protocol-and-remote-agents.md) section 6 |
| A13 | Publish dialog | eight groups to tick | Add: claims from human seats are published only when ticked | plan row 8.3 |

## B. Page actions with no capability behind them

File [20](20-interfaces-and-parity.md) is the list of record. A page action ships when its
capability exists on HTTP, CLI and MCP (or the registry says why a face is missing).

| # | Page action | Ruling | Wave |
|---|---|---|---|
| B1 | List sessions, sign out one, sign out everywhere | Not in the first build. The page has "Sign out" only. The rest needs a route in the memory platform | 10 |
| B2 | Transfer ownership, delete a workspace, change a member's role, rotate a key | Stay in the memory platform's Workbench and `am` CLI. The pages link there. No second copy in AD | none |
| B3 | Leave a workspace | `members.remove` accepts the caller's own id | 4 |
| B4 | Decline an invite; list the invites sent to me | Not in the first build. An invite arrives as a link and expires if unused | 10 |
| B5 | Change password with the current password | Stays in the memory platform. The page links to the reset flow | none |
| B6 | Search the debate list by topic; an outcome line per debate; archive search | `debates.list` gains `q` (topic contains) and returns `outcome`. The archive page is the same list with a status filter; no second capability | 4 (`q`), 7 (`outcome`) |
| B7 | Duplicate a debate; start a follow-up from a finished one; lineage | `debates.create` gains `from_debate_id`. The follow-up recalls the earlier result through memory. The lineage page ships with it: not built in the join row (deferred as [I-039](../../../issues/README.md) on 2026-11-24), built in row K.5 as the report's Lineage tab, where each carried item also shows its own state in the follow-up (`31813df`, `a007cd8`; ruling F70, corrected 2026-11-26) | 8 |
| B8 | "Carried over" items and each seat's opening position in the result | `debate-result/1` already has `positions[]`; `carried[]` is added with B7 | 7, 8 |
| B9 | A preview of what memory will recall before start | Not built. After start the room shows the `memory.recalled` event | none |
| B10 | Feishu bridge status | Read from `system.doctor` until 2026-11-24. Ruling F76: the debate server holds no Feishu setting, so `system.doctor` reports none; the page's one check is whether a sender is bound (`bridges.list`, an owner's, F65 and F77) | 10, join row |

The other way round: `members.add`, `seat_tokens.list` and `seat_tokens.revoke` have a web
face in file 20 and no page action. Row 6.0 adds them to pages 7.11 and 7.10.

## C. What the owner should look at first

The six choices at the end of [30-frontend-spec.md](30-frontend-spec.md), then rulings A1, A2
and A7 above: they change words and screens a user sees on every page.
