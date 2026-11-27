# 31 · Frontend spec: tokens, type, bilingual and theme rules

Parts: [30 overview and information architecture](30-frontend-spec.md) (sections 0, 1, 6) · [31 tokens and rules](31-frontend-tokens-and-rules.md) (2 to 5) · [32 core pages](32-frontend-pages-core.md) (7.0 to 7.6) · [33 more pages](33-frontend-pages-more.md) (7.7 to 7.16) · [34 components, live updates, accessibility, parity](34-frontend-components-live-parity.md) (8 to 10) · [tokens.css](tokens.css) · [contrast_check.py](contrast_check.py)

## 2. Design tokens

Token names in this document are the reference names (`bgSurface`). The CSS custom property is `--ds-` plus the kebab-case name (`--ds-bg-surface`). Tailwind maps its theme to these variables. No component contains a hex value; a lint rule rejects hex colours outside `tokens.css`.

### 2.1 What stays and what changes from the reference

Kept exactly: the four background steps, textPrimary, textSecondary, the dark link, dark success and warning, the shadow colour, square corners, 2px borders, hard-offset shadows, the single glow, Space Grotesk and Inter, uppercase English field labels, black label on the dark primary button and white on the light one.

Changed, each with its measured reason (ratios re-measured by `contrast_check.py`):

| Token | Theme | Reference | Adopted | Reason |
|---|---|---|---|---|
| accent family | both | gold | red | The brief. |
| textMuted | dark | #666666 | #8A8A8A | Reference is 3.66 on bg and 2.77 on bgSurface. |
| textMuted | light | #888888 | #606060 | Reference is 3.24 on bg and 3.54 on bgSurface. |
| linkHover | dark | #4D8A90 | #7FB8BE | Reference is 4.06 on bgSurface. Hover now lightens on dark. |
| link | light | #4A8A90 | #2C6B71 | Reference is 3.60 on bg. |
| linkHover | light | not given | #1F5257 | One step darker than the new link. |
| success | light | #16A34A | #0F6B31 | Reference is 3.01 on bg. |
| warning | light | #B45309 | #8A4A00 | Reference is 3.79 on bgTertiary. |
| error | dark | #EF4444 | #B27AFF | Must not be red. The reference is also 4.23 on bgSurface. |
| error | light | #DC2626 | #6D28D9 | Must not be red. |
| border | both | #333333 / #D0D0CB | kept for decoration; `borderStrong` added | The reference border on its input fill is 1.38 (dark) and 1.17 (light). It cannot mark a control. |

### 2.2 Token table

| Token | Dark | Light | Role |
|---|---|---|---|
| bg | #000000 | #F5F5F0 | Page. |
| bgSecondary | #111111 | #EAEAE5 | App bar, room bar, table header. |
| bgTertiary | #1A1A1A | #E0E0DB | Input fill, code block, skeleton, hover row. |
| bgSurface | #222222 | #FFFFFF | Card, dialog, drawer, speech block. |
| textPrimary | #FFFFFF | #1A1A1A | Body and headings. |
| textSecondary | #A0A0A0 | #555555 | Labels, meta lines, secondary cells. |
| textMuted | #8A8A8A | #606060 | Timestamps, placeholders, disabled labels. Never a full sentence. |
| border | #333333 | #D0D0CB | Card edges and dividers. Decorative only. |
| borderStrong (new) | #7A7A7A | #73736E | Boundary of every control: input, select, checkbox, secondary button, clickable chip. |
| accent | #FF4D4D | #C20F2C | Red 1. Primary button fill, wordmark, LIVE badge, now-speaking border, focused input border, selected tab bar. |
| accentHover | #E63B3B | #A00C24 | Red 2. Primary button on hover and press. |
| accentMuted | #3D0F12 | #F7DADA | Red 3. Fill of the now-speaking block and of a selected row. Always with a 4px accent bar or a 2px accent border: the wash alone is too faint to carry selection. |
| accentText (new) | #FF8A80 | #9B0E24 | Red 4. Red text and icons on any background and on the wash. |
| onAccent (new) | #000000 | #FFFFFF | Label on accent and accentHover fills. |
| accentGlow | rgba(255,77,77,0.20) | rgba(194,15,44,0.20) | The single blurred glow (blur 20). |
| link | #5B9AA0 | #2C6B71 | Text links, always underlined. Frame of a remote agent's avatar. |
| linkHover | #7FB8BE | #1F5257 | Link on hover. |
| error | #B27AFF | #6D28D9 | Error text, error border, destructive outline, FAILED badge. |
| onError (new) | #000000 | #FFFFFF | Label on a destructive button while it is pressed or hovered (error fill). |
| success | #22C55E | #0F6B31 | Completed system operations and "URL responded". Never "this claim is true". |
| warning | #F59E0B | #8A4A00 | Warning text and icon; the 2px border of a warning banner. |
| warningFill (new) | #F59E0B | #F59E0B | Fill of warning banners and of the PAUSED, OPEN and UNANSWERED badges. |
| onWarningFill (new) | #000000 | #000000 | Text and icon on warningFill. |
| shadow | #000000 | rgba(0,0,0,0.15) | Hard-offset shadows. |
| focusRing (new) | #FFFFFF | #000000 | Keyboard focus outline: 2px, with a 2px gap. Never drawn inset. |
| overlay (new) | rgba(0,0,0,0.60) | rgba(0,0,0,0.60) | Flat scrim behind dialog and drawer. |
| stanceSupport (new) | #99CCFF | #1F5FAD | SUPPORT. Solid rail and solid tile. |
| onStanceSupport (new) | #000000 | #FFFFFF | Anything drawn on the support fill. |
| stanceOppose (new) | = textPrimary | = textPrimary | OPPOSE. Hatched rail and hatched tile. |
| stanceNeutral (new) | = textSecondary | = textSecondary | NEUTRAL. Double-line rail and hollow tile. |

Kind and status colours are not separate tokens. One file, `web/src/ui/meaning.ts`, maps each meaning in 2.5 to an icon, a label key, a border style and one of the tokens above.

### 2.3 The red family

Eight reds, four jobs, named so reviews can talk about them:

| Job | Token | Dark | Light |
|---|---|---|---|
| Action fill | accent | Signal #FF4D4D | Crimson #C20F2C |
| Pressed fill | accentHover | Brick #E63B3B | Garnet #A00C24 |
| Selection wash | accentMuted | Oxblood #3D0F12 | Blush #F7DADA |
| Readable red | accentText | Coral #FF8A80 | Carmine #9B0E24 |

Red budget, checkable per screen: one filled accent button per view region. Accent also marks the wordmark, the current navigation item, the LIVE badge, a focused input border, a selected row or tab, and the block of the participant who has the turn. Nothing else is red. Checked boxes and filled meter segments use textPrimary, so a form full of ticks is not a wall of red.

### 2.4 Problem 1 solved: error versus brand red

Decision: error is violet, and it never appears without its shape and its word. Reason: with a red brand a red error is invisible as an error, and hue alone would still fail some viewers.

An error is always all four of these:

1. The `octagon-alert` icon. Nothing else in the product uses an octagon.
2. An uppercase label ERROR / 错误 in the `error` colour, then the message in textPrimary.
3. A 2px `error` border on a bgSurface block. There is no tinted error fill: a pale violet fill sits 7 to 10 delta E from the pale red selection wash.
4. Placement next to its cause: under the field, or at the top of the card that failed.

An invalid field has a 2px `error` border, the octagon inside its right edge and the message below. A focused field has an accent border, so a field that is focused and invalid shows the error border plus the focus ring.

A destructive button is an outline button: 2px `error` border, `error` label, an icon (`trash-2`, `square` for stop, `log-out`), a verb-plus-object label ("Stop the debate", "Remove member"). On hover and press it fills with `error` and the label takes `onError`. It is never accent-filled and never has the default focus in a dialog. Every destructive action opens a dialog that names the object; deleting a workspace or revoking a key also needs the name typed.

Never: a filled red destructive button, red error text, a red toast.

Measured separation of red and error (CIE76 delta E after simulation; 20 is the floor): at least 84 between either red fill and error in both themes, and at least 51 between the red text and error.

### 2.5 Problem 2 solved: stance, and every other coded meaning

Stance is encoded in this order: position, then shape, then label, then colour.

| Stance | Position | Rail on a speech block | Tile (16px square) | Label en / zh | Colour |
|---|---|---|---|---|---|
| Support | Left column; first in a row | 6px solid bar on the left edge | Solid fill | SUPPORT / 支持 | stanceSupport |
| Oppose | Right column; last in a row | 6px bar on the right edge, 45-degree hard stripes (2px ink, 2px gap) | Hatched | OPPOSE / 反对 | stanceOppose |
| Neutral | Centre column | 6px bar on the top edge drawn as two 2px lines with a 2px gap | Hollow, 2px outline | NEUTRAL / 中立 | stanceNeutral |

- The stance label is always written in textPrimary. Stance colour is used only for the rail and the tile, never as text colour and never as a chip fill.
- The stripes are the only texture in the product. They are hard-stop stripes, not a soft gradient.
- In wireframes the tiles are drawn `[#]` SUPPORT, `[/]` OPPOSE, `[=]` NEUTRAL. The words are the glossary's ([40-i18n.md](40-i18n.md) section 8; 35 A2).
- A judge seat has no stance tile. It shows the `scale` icon and the label JUDGE / 裁判.
- A second reason for leaving green and red: in Chinese markets red means up and green means down, the reverse of the Western reading.

Border styles carry one meaning each across the product: **solid** is settled or normal; **dashed** is an open dispute or something pending; **dotted** is not checked; **double** is a participant that is not on this server.

| Group | Value (server code) | Icon (Lucide) | Shape rule | Label en / zh | Token |
|---|---|---|---|---|---|
| Kind | local agent (`claude_code`, `codex`) | `terminal` | Avatar, solid frame | Local agent / 本地智能体 | textPrimary |
| Kind | remote agent, endpoint (`a2a`) | `network` | Avatar, double frame | Remote agent / 远程智能体 | link |
| Kind | remote agent, dial-in (`connected`) | `plug` | Avatar, double frame | Connected agent / 接入智能体 | link |
| Kind | human debater (`human`) | none: initials | Avatar, inverse fill | Human / 真人 | textPrimary |
| Role | host (service role `host`: the creator and the workspace owners) | `gavel` | 4px accent bar on the avatar's bottom edge | Host / 房主 | accent |
| Role | observer (service role `participant`) | `eye` | Avatar, borderStrong frame | Observer / 旁听者 | textSecondary |
| Role | judge | `scale` | Avatar, solid frame | Judge / 裁判 | textPrimary |
| Debate | draft | `file-pen` | Outlined badge | Draft / 草稿 | textMuted |
| Debate | queued | `loader` | Outlined badge | Starting / 启动中 | textSecondary |
| Debate | running | `radio` | Filled badge | Live / 进行中 | accent fill, onAccent label |
| Debate | paused | `pause` | Filled badge | Paused / 已暂停 | warningFill, onWarningFill label |
| Debate | completed | `flag` | Outlined badge | Finished / 已结束 | textPrimary |
| Debate | stopped | `square` | Outlined dashed badge | Stopped, partial record / 已中止（部分记录） | textSecondary |
| Debate | failed | `octagon-alert` | Outlined badge | Failed, partial record / 运行失败（部分记录） | error |
| Claim | `open` | `shield-question` | Dotted border; filled badge | Open / 未经质询 | warningFill badge |
| Claim | `contested`, sub-label attacked (a rebut not yet answered) | `swords` | Dashed border | Contested: attacked / 有争议：受到反驳 | textPrimary |
| Claim | `contested`, sub-label defended (every rebut answered) | `shield-check` | Dashed border | Contested: defended / 有争议：已答辩 | textPrimary |
| Claim | `conceded` | `handshake` | Solid border, text in textSecondary | Conceded / 已让步 | textSecondary |
| Claim | `agreed` | `check-check` | Solid border plus a 4px textPrimary bar on the left edge | Agreed / 一致认可 | textPrimary |
| Claim | `unanswered` | `shield-off` | Dashed border; filled badge | Unanswered / 未答辩 | warningFill badge |
| Link | `reachable: true` | `link` | Chip, solid border | URL responded, not fact-checked / URL 有响应（未核实内容） | success |
| Link | `reachable: false` | `unlink` | Chip, dashed border | URL did not respond / URL 无响应 | error |
| Link | `reachable: null` | `link-2` | Chip, dotted border | Not checked / 未检查 | textMuted |
| Source | `grounded: true` | `search-check` | Small mark on the chip | From the agent's own search / 来自该智能体的检索 | textSecondary |
| Source | `grounded: false`, web research on | `search-x` | Small mark on the chip | Not seen in its search results / 未出现在检索结果中 | warning |
| Source | `grounded: null` (the hub cannot see the seat's search) | `search` | Small mark on the chip, dotted | Search not checked / 未检查检索 | textMuted |
| Source | `contradicted` (another seat cites a source against a claim this one supports) | `arrow-left-right` | Small mark on the chip, dashed | Contradicted / 有反证 | textPrimary |

What the claim words mean, in the words the tooltip uses:

- **Open**: nobody has replied to this claim. It is not agreement.
- **Contested: attacked**: another seat rebutted it and its owner has not answered yet.
- **Contested: defended**: it was attacked and its owner answered. Nobody ruled on who was right.
- **Conceded**: its owner gave it up, in the round shown.
- **Agreed**: every other active debater conceded it. The seats agree; that is not a checked fact.
- **Unanswered**: it was attacked, its owner was told to answer, spoke again, and did not.

"Survived" in the report means agreed, or contested and defended. "Did not survive" means conceded or unanswered. "Never tested" means open. No status is green, because green would read as "true". A source row never shows a state the hub did not measure: "not checked" is shown as not checked, never as false (35 A12). The words are the five ledger states, `open`, `contested`, `conceded`, `agreed` and `unanswered` ([11-discussion-protocol-and-remote-agents.md](11-discussion-protocol-and-remote-agents.md), section 4.1; ruling 35 A1). The result document lists claims under `agreed`, `contested`, `unanswered_attacks`, `unexamined` and `conceded`. Attacked and defended are only sub-labels of `contested`, taken from who made the last reply: the client shows "defended" when every standing rebut has an `answered_round`. The CLI and MCP print the state code; a client that prints a sub-label uses the same rule.

### 2.6 Contrast ratios (my own run)

Produced by `python3 -I contrast_check.py`, the script in this folder ([contrast_check.py](contrast_check.py); standard library only; it asserts three published values before it runs and exits 1 on any failure). Result of the last run: **188 gated checks, 0 failures**. The script prints every table below.

Rule the first two tables prove: every text token passes 4.5:1 on all four backgrounds, and every boundary or mark token passes 3:1 on all four. So any text token may sit on any background token without a lookup.

Dark, text on the four backgrounds (needs 4.5):

| Token | Hex | on bg | on bgSecondary | on bgTertiary | on bgSurface |
|---|---|---|---|---|---|
| textPrimary | #FFFFFF | 21.00 | 18.88 | 17.40 | 15.91 |
| textSecondary | #A0A0A0 | 8.03 | 7.22 | 6.66 | 6.08 |
| textMuted | #8A8A8A | 6.08 | 5.47 | 5.04 | 4.61 |
| accentText | #FF8A80 | 9.20 | 8.27 | 7.62 | 6.97 |
| link | #5B9AA0 | 6.57 | 5.91 | 5.45 | 4.98 |
| linkHover | #7FB8BE | 9.50 | 8.54 | 7.88 | 7.20 |
| error | #B27AFF | 7.12 | 6.40 | 5.90 | 5.39 |
| success | #22C55E | 9.22 | 8.29 | 7.64 | 6.98 |
| warning | #F59E0B | 9.78 | 8.79 | 8.10 | 7.41 |

Dark, boundaries and marks on the four backgrounds (needs 3.0):

| Token | Hex | on bg | on bgSecondary | on bgTertiary | on bgSurface |
|---|---|---|---|---|---|
| borderStrong | #7A7A7A | 4.89 | 4.40 | 4.05 | 3.71 |
| accent | #FF4D4D | 6.42 | 5.77 | 5.32 | 4.86 |
| error | #B27AFF | 7.12 | 6.40 | 5.90 | 5.39 |
| focusRing | #FFFFFF | 21.00 | 18.88 | 17.40 | 15.91 |
| stanceSupport | #99CCFF | 12.44 | 11.18 | 10.31 | 9.42 |
| stanceOppose | #FFFFFF | 21.00 | 18.88 | 17.40 | 15.91 |
| stanceNeutral | #A0A0A0 | 8.03 | 7.22 | 6.66 | 6.08 |

Dark, fixed pairs:

| Foreground | Background | Ratio | Needs | Use |
|---|---|---|---|---|
| onAccent #000000 | accent #FF4D4D | 6.42 | 4.5 | Primary button label |
| onAccent #000000 | accentHover #E63B3B | 5.05 | 4.5 | Primary button label, hover and pressed |
| onError #000000 | error #B27AFF | 7.12 | 4.5 | Destructive button label on its pressed fill |
| onWarningFill #000000 | warningFill #F59E0B | 9.78 | 4.5 | Warning banner, PAUSED badge |
| onStanceSupport #000000 | stanceSupport #99CCFF | 12.44 | 4.5 | Anything on the support fill |
| bg #000000 | textPrimary #FFFFFF | 21.00 | 4.5 | Inverse label on a selected chip or segment |
| textPrimary #FFFFFF | accentMuted #3D0F12 | 16.46 | 4.5 | Text on a selected row and on the now-speaking block |
| textSecondary #A0A0A0 | accentMuted #3D0F12 | 6.30 | 4.5 | Meta text on the wash |
| textMuted #8A8A8A | accentMuted #3D0F12 | 4.77 | 4.5 | Timestamp on the wash |
| accentText #FF8A80 | accentMuted #3D0F12 | 7.21 | 4.5 | Red label on the wash |
| link #5B9AA0 | accentMuted #3D0F12 | 5.15 | 4.5 | Link inside a selected row |
| accent #FF4D4D | accentMuted #3D0F12 | 5.03 | 3.0 | Accent border and bar against the wash |
| borderStrong #7A7A7A | accentMuted #3D0F12 | 3.84 | 3.0 | Control boundary inside a selected row |
| error #B27AFF | accentMuted #3D0F12 | 5.58 | 3.0 | Error icon inside a selected row |
| success #22C55E | accentMuted #3D0F12 | 7.23 | 3.0 | Success icon inside a selected row |
| warning #F59E0B | accentMuted #3D0F12 | 7.67 | 3.0 | Warning icon inside a selected row |
| stanceSupport #99CCFF | accentMuted #3D0F12 | 9.75 | 3.0 | Support rail on the now-speaking block |
| stanceNeutral #A0A0A0 | accentMuted #3D0F12 | 6.30 | 3.0 | Neutral rail on the now-speaking block |
| focusRing #FFFFFF | accentMuted #3D0F12 | 16.46 | 3.0 | Focus ring on a selected row |
| warning #F59E0B | bg #000000 | 9.78 | 3.0 | Border of a warning banner |

Light, text on the four backgrounds (needs 4.5):

| Token | Hex | on bg | on bgSecondary | on bgTertiary | on bgSurface |
|---|---|---|---|---|---|
| textPrimary | #1A1A1A | 15.91 | 14.42 | 13.14 | 17.40 |
| textSecondary | #555555 | 6.82 | 6.18 | 5.63 | 7.46 |
| textMuted | #606060 | 5.75 | 5.21 | 4.75 | 6.29 |
| accentText | #9B0E24 | 7.74 | 7.01 | 6.39 | 8.46 |
| link | #2C6B71 | 5.57 | 5.05 | 4.60 | 6.09 |
| linkHover | #1F5257 | 7.99 | 7.24 | 6.60 | 8.74 |
| error | #6D28D9 | 6.50 | 5.89 | 5.36 | 7.10 |
| success | #0F6B31 | 6.06 | 5.49 | 5.01 | 6.63 |
| warning | #8A4A00 | 6.27 | 5.69 | 5.18 | 6.86 |

Light, boundaries and marks on the four backgrounds (needs 3.0):

| Token | Hex | on bg | on bgSecondary | on bgTertiary | on bgSurface |
|---|---|---|---|---|---|
| borderStrong | #73736E | 4.36 | 3.95 | 3.60 | 4.77 |
| accent | #C20F2C | 5.65 | 5.12 | 4.67 | 6.18 |
| error | #6D28D9 | 6.50 | 5.89 | 5.36 | 7.10 |
| focusRing | #000000 | 19.20 | 17.40 | 15.85 | 21.00 |
| stanceSupport | #1F5FAD | 5.82 | 5.27 | 4.81 | 6.37 |
| stanceOppose | #1A1A1A | 15.91 | 14.42 | 13.14 | 17.40 |
| stanceNeutral | #555555 | 6.82 | 6.18 | 5.63 | 7.46 |

Light, fixed pairs:

| Foreground | Background | Ratio | Needs | Use |
|---|---|---|---|---|
| onAccent #FFFFFF | accent #C20F2C | 6.18 | 4.5 | Primary button label |
| onAccent #FFFFFF | accentHover #A00C24 | 8.16 | 4.5 | Primary button label, hover and pressed |
| onError #FFFFFF | error #6D28D9 | 7.10 | 4.5 | Destructive button label on its pressed fill |
| onWarningFill #000000 | warningFill #F59E0B | 9.78 | 4.5 | Warning banner, PAUSED badge |
| onStanceSupport #FFFFFF | stanceSupport #1F5FAD | 6.37 | 4.5 | Anything on the support fill |
| bg #F5F5F0 | textPrimary #1A1A1A | 15.91 | 4.5 | Inverse label on a selected chip or segment |
| textPrimary #1A1A1A | accentMuted #F7DADA | 13.26 | 4.5 | Text on a selected row and on the now-speaking block |
| textSecondary #555555 | accentMuted #F7DADA | 5.68 | 4.5 | Meta text on the wash |
| textMuted #606060 | accentMuted #F7DADA | 4.79 | 4.5 | Timestamp on the wash |
| accentText #9B0E24 | accentMuted #F7DADA | 6.44 | 4.5 | Red label on the wash |
| link #2C6B71 | accentMuted #F7DADA | 4.64 | 4.5 | Link inside a selected row |
| accent #C20F2C | accentMuted #F7DADA | 4.71 | 3.0 | Accent border and bar against the wash |
| borderStrong #73736E | accentMuted #F7DADA | 3.63 | 3.0 | Control boundary inside a selected row |
| error #6D28D9 | accentMuted #F7DADA | 5.41 | 3.0 | Error icon inside a selected row |
| success #0F6B31 | accentMuted #F7DADA | 5.05 | 3.0 | Success icon inside a selected row |
| warning #8A4A00 | accentMuted #F7DADA | 5.23 | 3.0 | Warning icon inside a selected row |
| stanceSupport #1F5FAD | accentMuted #F7DADA | 4.85 | 3.0 | Support rail on the now-speaking block |
| stanceNeutral #555555 | accentMuted #F7DADA | 5.68 | 3.0 | Neutral rail on the now-speaking block |
| focusRing #000000 | accentMuted #F7DADA | 16.00 | 3.0 | Focus ring on a selected row |
| warning #8A4A00 | bg #F5F5F0 | 6.27 | 3.0 | Border of a warning banner |

Pairs that are not relied on, printed so nobody relies on them:

| Pair | Dark | Light | Rule that follows |
|---|---|---|---|
| border on bg / bgSurface / bgTertiary | 1.66 / 1.26 / 1.38 | 1.42 / 1.55 / 1.17 | `border` is decoration. A control's edge is `borderStrong`. |
| warningFill on bg | 9.78 | 1.96 | A warning banner always has a 2px `warning` border. |
| white label on accent | 3.27 | 6.18 | The dark primary label is black, as in the reference. |
| focusRing on accent / accentHover / error fill | 3.27 / 4.16 / 2.95 | 3.40 / 2.57 / 2.96 | The ring is drawn 2px outside the control and is judged against the surface behind it. It is never drawn inset. |

Colour difference under simulated colour vision (CIE76 delta E; Machado 2009 matrices at full severity). Gated pairs must reach 20 in every column:

| Pair | Dark: normal / protan / deutan / tritan | Light: normal / protan / deutan / tritan | Gate |
|---|---|---|---|
| accent vs error | 100 / 86 / 104 / 84 | 113 / 98 / 118 / 98 | pass |
| accentHover vs error | 101 / 89 / 105 / 89 | 108 / 96 / 112 / 86 | pass |
| accentText vs error | 84 / 77 / 89 / 51 | 106 / 95 / 110 / 84 | pass |
| stanceSupport vs stanceOppose | 36 / 32 / 39 / 36 | 57 / 57 / 59 / 43 | pass |
| stanceSupport vs stanceNeutral | 34 / 32 / 35 / 34 | 48 / 46 / 51 / 28 | pass |
| stanceOppose vs stanceNeutral | 34 / 34 / 34 / 34 | 27 / 27 / 27 / 27 | pass |
| accent vs stanceSupport | 102 / 62 / 80 / 121 | 99 / 66 / 92 / 112 | pass |
| error vs stanceSupport | 62 / 39 / 31 / 43 | 64 / 36 / 29 / 27 | pass |
| error vs link | 83 / 54 / 47 / 41 | 108 / 72 / 67 / 34 | pass |
| accent vs warningFill | 58 / 49 / 30 / 41 | 65 / 63 / 44 / 45 | pass |
| accent vs success | 129 / 34 / 11 / 132 | 104 / 15 / 21 / 111 | not gated |
| accent vs warning | 58 / 49 / 30 / 41 | 44 / 23 / 9 / 43 | not gated |
| success vs warning | 92 / 21 / 39 / 92 | 66 / 13 / 26 / 71 | not gated |
| success vs link | 67 / 58 / 48 / 20 | 41 / 38 / 34 / 6 | not gated |
| link vs stanceSupport | 33 / 29 / 29 / 21 | 47 / 38 / 39 / 9 | not gated |
| error vs warning | 136 / 131 / 133 / 49 | 132 / 120 / 124 / 55 | not gated |

Reading: the pairs the brief names (brand against error, the three stances against each other) are safe for every kind of colour vision. Five pairs collapse for some viewers. They are kept apart by form: `success` only appears with a check-style icon and a status word; `warning` text only with `triangle-alert`; a link is always underlined text while stance colour is only ever a bar or a tile. This is why principle 4 (section 1, [30-frontend-spec.md](30-frontend-spec.md)) is absolute and why no status is a bare coloured dot.

Failures found and fixed while merging:

| Failure | Measured | Fix |
|---|---|---|
| A dark violet with enough contrast (#B27AFF) against the two source blues for support (#5AA9FF, #6CB6FF) | 6 and 14 delta E for deuteranopes | Dark support becomes #99CCFF: 31. |
| result-first light link, success, warning on bgTertiary | 4.34, 3.79, 3.79 (need 4.5) | Adopted #2C6B71, #0F6B31, #8A4A00: 4.60, 5.01, 5.18. |
| result-first dark error on bgSurface | 4.55, no margin | #B27AFF: 5.39. |
| room-first pink error against its coral red text | 29 delta E | Violet: 51. |
| room-first tinted error fill against the selection wash | 10 (dark), 7 (light) | No tinted error fill. |
| Ink focus ring against a filled violet or pressed red button | 2.95, 2.57 | The ring has a 2px gap and is never inset. |

Tight values to re-check if any colour changes: dark textMuted on bgSurface (4.61), light link on bgTertiary (4.60) and on the wash (4.64), light textMuted on bgTertiary (4.75), light stanceOppose against stanceNeutral (27).

## 3. Typography, spacing, border, shadow, motion, icons

### 3.1 Type

Font stacks:

The stacks are those of [40-i18n.md](40-i18n.md) section 10, which wins on fonts (35 A10):

- Heading and button: `"Space Grotesk", "Inter", "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif`, weight 700, letter-spacing 0.5px (0 for Chinese).
- Body: `"Inter", "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif`.
- Mono (ids, commands, keys, timers): `ui-monospace, "SF Mono", Menlo, Consolas, "Noto Sans Mono CJK SC", monospace`.

Space Grotesk and Inter are self-hosted woff2 (weights 400, 500, 700). No Chinese webfont is shipped: a full Chinese font is over 10 MB, so the stack falls through to the installed one.

| Name | Size / line height | Font, weight | Use |
|---|---|---|---|
| display | 32 / 40 | Heading 700 | Wordmark on sign-in, verdict statement |
| h1 | 24 / 32 | Heading 700 | Page title |
| h2 | 20 / 28 | Heading 700 | Section title |
| h3 | 16 / 24 | Heading 700 | Card title, speaker name |
| reading | 16 / 26 | Body 400 | Speech text and report prose only |
| ui | 14 / 20 | Body 400 | Controls, table cells, everything else |
| small | 13 / 20 | Body 400 | Meta lines, helper text |
| label | 11 / 16 | Body 700, uppercase, letter-spacing 1px; Chinese: the same size and weight, no transform, no spacing | Field labels, badges, column headers |
| button | 14 / 20 | Heading 700, letter-spacing 0.5px | Buttons, tabs |
| mono | 13 / 20 | Mono 400 | Ids (`A1`, `S12`, `[3]`), commands, keys |

Timers, counters and table numbers set `font-variant-numeric: tabular-nums`. The smallest text is 11px and only for uppercase labels. Speech text is never under 16px and can be set to 18 or 20 (section 7.14, [33-frontend-pages-more.md](33-frontend-pages-more.md)).

### 3.2 Spacing and layout

A 4px base: 0, 4, 8, 12, 16, 24, 32, 48, 64. No other values. Card padding is 24 (16 at 390px). The gap between cards is 16. The gap between a label and its field is 8. Page padding is 32 (16 at 390px).

Control height is 40; 32 in dense tables; 44 at 768px and below. A touch target is never under 44 by 44 at 768px and below.

Breakpoints: 390 (phone), 768 (tablet), 1280 (the room's side panel docks). Content max width is 1200, except the room, which uses the full width. Pages are designed and reviewed at 390 and 1440.

### 3.3 Border and corner

- Border radius is 0 on every element: buttons, inputs, cards, chips, badges, avatars, checkboxes, radio buttons, toasts, dialogs, the scrollbar thumb and the focus ring.
- Borders are 2px. Solid, dashed, dotted and double carry the meanings in 2.5 and nothing else. Dividers inside a card are 2px `border`.
- A radio button is a square with a smaller filled square. A checkbox is a square with a `check` icon.

### 3.4 Shadow

| Name | Value | Use |
|---|---|---|
| shadowCard | 4px 4px 0 `shadow` | Cards, dialogs, drawers, primary buttons at rest |
| shadowSmall | 2px 2px 0 `shadow` | Chips, badges, secondary buttons, toasts, and the hover state of anything with shadowCard |
| glow | 0 0 20px `accentGlow` | The block of the participant who has the turn. One per screen, nowhere else. |

Press behaviour: on hover the control moves 2px right and 2px down and its shadow shrinks to shadowSmall; on press it moves 4px and the shadow is removed. No ripple, no gradient, no backdrop blur. On the dark page background the black shadow cannot be seen, so a card placed directly on `bg` relies on its border; that matches the reference.

### 3.5 Motion

| Thing | Motion |
|---|---|
| Hover colour, press translate | 120ms linear |
| Dialog, drawer, toast | 160ms linear, an 8px slide, no bounce |
| Theme change | none: colours switch at once |
| Live caret in the now-speaking strip | 2px by 1em accent block, 1s `steps(2)` blink |
| New speech block | none: it appears |
| Claim status change | the status badge inverts for 600ms, then settles |
| Stream | never scrolls with animation; it jumps, and only when the viewer is already at the bottom |

With `prefers-reduced-motion: reduce`, every duration is 0 and nothing blinks.

### 3.6 Icons

Lucide (ISC licence) through `lucide-vue-next`. Sizes 16, 20, 24. Stroke 2 to match borders, with `stroke-linecap: butt` and `stroke-linejoin: miter` set globally. `web/src/ui/meaning.ts` maps every meaning to an icon name; components import meanings, not icon names. A unit test asserts that every name in the map exists in the installed Lucide package, because Lucide renames icons between releases. An icon-only button has an `aria-label` and a tooltip.

No emoji anywhere: not in navigation, toasts, empty states, translated strings, system lines or report headings. Text written by agents is content and is shown as written.

Fixed meanings beyond 2.5 (do not reuse these icons for anything else):

| Meaning | Icon | Meaning | Icon |
|---|---|---|---|
| Pause / resume | `pause` / `play` | Message to the room | `message-square-plus` |
| Stop | `square` | Reply link between speeches | `corner-down-right` |
| Error | `octagon-alert` | Open question | `circle-help` |
| Warning | `triangle-alert` | Blind spot | `eye-off` |
| Success | `square-check` | Memory | `brain` |
| Connected / offline | `wifi` / `wifi-off` | Access key | `key-round` |
| Theme light / dark / system | `sun` / `moon` / `monitor` | Language | `languages` |
| No access | `lock` | Follow-up debate | `git-branch` |

## 4. Bilingual rules

1. **What is translated.** Every string the application writes: navigation, labels, buttons, placeholders, helper text, validation and server error messages, empty, loading and error states, toasts, dialog text, `aria-label`s, page titles, the names of stages, stances, statuses, roles and kinds, the fixed headings of a report and of its Markdown export, and CLI help. MCP tool names and descriptions stay English, because their reader is a model ([40-i18n.md](40-i18n.md), section 4).
2. **What is never translated.** Debate content: topic, brief, role descriptions, speeches, claims, source titles, the judge's synthesis, messages to the room. Also names, URLs, ids and command snippets. There is no automatic translation of a transcript.
3. **Enumerations arrive as codes** (`support`, `rebuttal`, `paused`, `contested`) and are mapped in the client to one catalogue key per code. The families `stage.*`, `stance.*` and `status.*` carry the same text as the server catalogue. A raw code or enum name on screen is a bug.
4. **Server messages.** An error arrives as the envelope `{code, message, message_zh, request_id, details}` ([20-interfaces-and-parity.md](20-interfaces-and-parity.md), section 4.2), with codes such as `UNAUTHORIZED`, `RATE_LIMITED` and `DEBATE_STATE_CONFLICT`. `message` is already in the reader's language, because the client sends `X-AD-Lang` on every call. The page shows `message` with the request id, adds its own next step, and branches on `code`, never on the text. A field error shows `error.field.<reason>`.
5. **Library and files.** `vue-i18n`, locales `en` and `zh`, one flat JSON file per locale: `web/src/locales/en.json` and `web/src/locales/zh.json`, loaded with the `flatJson` option ([40-i18n.md](40-i18n.md), section 3). Dated 2026-11-27: the server's catalogue is three files per language since `c87f397`, merged by `catalogue()` in `agents_debate/i18n.py`; the flat keys of this rule hold.
6. **Key naming.** `surface.area.name`, each part in lower snake case; codes and enum values keep their own spelling: `nav.debates`, `room.seats.title`, `common.cancel`. A key describes the place, not the English text. No key is the start of another key.
7. **Fallback.** A key missing in `zh` shows the English string, never the key, and logs once in a development build. The build fails when the two locales do not have the same key set.
8. **How the language is chosen**, in order: the cookie `ad_ui_language` (`en` or `zh`, written by the language switch, kept one year); else the browser's languages, where any `zh` variant gives `zh`; else `en`. The choice is stored per browser and sent on every call as the header `X-AD-Lang`. From Wave 10 a saved account language sits between the first two steps ([40-i18n.md](40-i18n.md), sections 2.1 and 7). The switch is in the app bar on every page, including sign-in and error pages, and takes effect without a reload. `<html lang>` follows it (`en` or `zh-Hans`).
9. **Debate language is a separate setting.** A debate has `language`, stored as `en` or `zh`. A request that leaves it out means `auto`: the server settles it once from the topic ([40-i18n.md](40-i18n.md), section 2.2). It is set in step 1 of the new-debate flow and tells the agents and the judge which language to write in. The interface language never changes it. The room bar and the report show a chip, "DEBATE: 中文". A person using the English interface can watch a Chinese debate and the reverse.
10. **Mixed text in one transcript.** Each speech, claim and message block carries a `lang` attribute, taken from the debate language unless the server marks the block otherwise, so fonts, line breaking and screen-reader voice switch per block. The chrome around the block follows the interface language. No space is inserted or removed between Chinese and Latin text; `text-autospace: normal` is set where the browser supports it.
11. **Chinese typography.** Reading text is 16 / 28 with `line-break: strict`. Headings have letter-spacing 0. A Chinese field label has the size and weight of the English one (11 / 16, weight 700), no letter spacing and no uppercase transform ([40-i18n.md](40-i18n.md) section 10; 35 A10). No italics and no synthesised bold (`font-synthesis: none`); emphasis is weight 700. Interface strings use full-width punctuation.
12. **Line length.** English reading text: `max-inline-size: 68ch`. Chinese or mixed reading text: `38em`.
13. **Layout tolerance.** Every button and tab holds a string 40 percent longer than the English one without clipping. Table headers wrap to two lines; they do not truncate. Every button is tested with the longer of its two strings.
14. **Dates.** `Intl.DateTimeFormat` with the interface language and the browser's time zone, 24-hour. English `21 Nov 2026, 15:02`; Chinese `2026年11月21日 15:02`. Under 24 hours old: relative ("3 min ago", "3 分钟前") with the absolute time in the tooltip and in `<time datetime>`. Inside a room a speech's timestamp is elapsed debate time (`00:41:07`), because that is the same number for every viewer in every time zone; the wall-clock time is in the tooltip.
15. **Numbers.** `Intl.NumberFormat` per locale. Durations are `mm:ss` or `hh:mm:ss`. Confidence is a word (Low, Medium, High / 低, 中, 高), never a percentage.
16. **Sentences are never built by joining fragments.** Counts use `vue-i18n` plural forms with named parameters (`{count} speeches`, `{count} 次发言`).

Fixed vocabulary, so the debate product and the memory Workbench say the same thing ("空间" and "访问密钥" match the Workbench). The glossary in [40-i18n.md](40-i18n.md), section 8, is the authority for both repos; where a word here differs, the glossary wins:

| English | Chinese | English | Chinese |
|---|---|---|---|
| Workspace | 空间 | Claim | 主张 |
| Debate | 辩论 | Rebuttal | 反驳 |
| Room | 房间 | Evidence, source | 证据、来源 |
| Report | 报告 | Concession | 让步 |
| Host (a person) | 房主 | Open question | 待解问题 |
| Debater | 辩手 | Blind spot | 盲点 |
| Observer | 旁听者 | Dissent | 异议 |
| Judge | 裁判 | Verdict, confidence | 裁决、置信度 |
| SUPPORT / OPPOSE / NEUTRAL | 支持 / 反对 / 中立 | Memory | 记忆 |
| Message to the room | 向房间发言 | Publish to memory | 发布到记忆 |
| Follow-up debate | 后续辩论 | Agent | 智能体 |
| Live / Paused / Finished | 进行中 / 已暂停 / 已结束 | Access key | 访问密钥 |
| Moderator (the engine only) | 主持人 | Agreed (a claim) | 一致认可 |

## 5. Theme rules

1. Three choices: Light, Dark, System. A new browser starts on System; when the system reports no preference the result is Dark, the reference default.
2. Storage: `localStorage["ds.theme"]`, per browser.
3. Application: `index.html` ships `<html class="dark">`. An inline script, before first paint, removes the class when the stored or system choice is light, so there is no flash. `tokens.css` defines the dark values on `:root` and the light values on `html:not(.dark)`. The base stylesheet sets `color-scheme: dark` on `html.dark` and `color-scheme: light` on `html:not(.dark)` so native scrollbars and form controls match. In System mode a `matchMedia` listener switches live.
4. The switch is a three-state control in the app bar next to the language switch (`sun` Light, `moon` Dark, `monitor` System), present on sign-in and error pages too.
5. The light theme is not an inversion: the accent family, link, error, success and warning all darken (section 2.2).
6. The theme changes at once, with no colour transition.
7. Re-check in each theme, on every page, before sign-off:
   - `contrast_check.py` exits 0 after any token change;
   - the primary button label (black in dark, white in light);
   - the now-speaking block (wash, accent border, glow);
   - the hatched rail and tile against bgSurface and against the wash;
   - hard shadows where a control sits on bgSurface (in light they are 15 percent black, so also check on bg and bgSecondary);
   - an error block next to a primary button and next to a selected row, in a normal and in a greyscale screenshot;
   - the focus ring on a primary button, an input, a tab, a table row and a claim card;
   - disabled controls are recognisable and are not readable as active;
   - a transcript with both Chinese and English speeches;
   - the confidence meter and skeletons use tokens, not fixed colours;
   - the browser `theme-color` meta tag matches bgSecondary;
   - the print stylesheet of the report always uses the light tokens.
