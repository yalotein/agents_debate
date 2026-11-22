# Browser Acceptance Cases

> Retired: these W cases were written for the Streamlit GUI, which plan row 6.5 removed. The Vue web app's browser checks are the tier-2 tests in `tests/web/` (two browsers on real services, every page in English and Chinese, light and dark, at 1440 and 390 wide).

These cases require a real browser against the frozen candidate. Component tests, source inspection, and a page-open screenshot do not satisfy them. Record browser version, viewport, server command, network/console errors, timestamps, debate ID, and sanitized screenshots/video.

| ID | Real action | Required result |
|---|---|---|
| W01 | Open a fresh browser profile and visit Home, then navigate every page. | Home and navigation load without stale state, exceptions, or dead links. |
| W02 | Configure 2, 3, and 4 distinct agents; change stance, role, rounds, shuffle, and termination. | Every saved value reaches the created debate exactly once. |
| W03 | Submit duplicate names, empty/oversized topics, invalid agent counts, then refresh. | Invalid input is blocked with actionable inline errors; refresh does not create a debate. |
| W04 | Complete the core workflow once in English and once in Chinese. | Labels, help, validation, runtime status, and results use the selected language consistently. |
| W05 | Test installed/logged-in, missing, and logged-out Claude CLI states. | Start is enabled only when usable; all failures have actionable diagnostics. |
| W06 | Run a real minimum debate and observe it from first speech through conclusion. | Stage, round, speaker, transcript, metrics, and terminal state update accurately. |
| W07 | During a real speech, mention an agent, interrupt, pause, resume with text, then stop another run. | Commands act once, in order; stale speech is discarded and status is honest. |
| W08 | Refresh during a live debate and after completion. | UI distinguishes live process state from durable archive state and never claims false resume. |
| W09 | Inspect a completed result. | Conclusion, consensus, messages, resources, citation state, and status match the archive. |
| W10 | Reopen one completed, one stopped, and one provider-error archive. | Each opens with its actual terminal status and retained partial data. |
| W11 | Place corrupt, partial, and unknown-schema archives in a disposable outputs directory. | Bad records are isolated with a readable error; the archive list remains usable. |
| W12 | Run with memory absent, enabled, recalled, and unavailable. | UI never presents disabled/degraded memory as successful recall. |
| W13 | Start with 0, 1, 2, and 4 configured Feishu bots. | Configuration state and available actions match the actual credentials without revealing them. |
| W14 | Open two independent browser profiles. | Session state, selected debate, controls, and archives do not cross. |
| W15 | Start two real debates concurrently from separate profiles. | Provider processes, transcript, result, controls, and output paths remain isolated. |
| W16 | Exercise refresh, back/forward, and duplicate tab before/during/after a debate. | No duplicate start/control, state theft, or misleading resume occurs. |
| W17 | Submit HTML, script-like Markdown, unsafe links, and secret-shaped text. | Content is inert, links are safe, and secrets are not rendered into logs or exports. |
| W18 | Throttle the provider during a long speech while observing resource use. | UI remains responsive, explains waiting, and memory use stays bounded. |
| W19 | Repeat primary actions at 1280x720 and a mobile-width viewport. | Controls and critical state remain visible and operable without overlap. |
| W20 | Capture browser console, network panel, and server log for the full workflow. | There are no unexplained errors, failed requests, or sensitive values. |
| W21 | Compare the current workflow with every published screenshot/video. | Media matches current navigation, controls, wording, and capability. |
| W22 | Follow GUI installation from each public documentation entry. | Every entry states and successfully uses the source-checkout-only GUI path. |

## Cross-surface authorization and routing

| IDs | Negative action | Required result |
|---|---|---|
| H12, H16 | From browser B, attempt to control browser A's debate by guessed/replayed identifiers. | Access is denied without disclosing state and browser A continues normally. |
| H14, S01-S05 | Call every control route with missing, wrong, rotated, and leaked-in-URL tokens plus malformed/oversized bodies. | Requests fail closed with bounded bodies and redacted logs; tokens are accepted only via the documented channel. |
| F17-F18 | Access webhook root/health/status/control through loopback and the selected ingress. | Public informational routes reveal no private state; control is authenticated off-loopback. |
| D04-D05 | Complete configure-to-archive from a client containing only a browser. | TLS and access control are effective; no local Python, Claude, database, or source checkout is needed. |
