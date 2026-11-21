# 16 · Bilingual user

**Lens:** English and Chinese on every surface
**Score:** **5.2 / 10**
**Bottom line:** agents_memory is close to bilingual: one error catalog, two locale files in step (176 keys each, 0 missing), a CLI text table and en/zh mail templates. agents_debate is bilingual only in the Streamlit screen labels (172 keys each, 0 missing); its CLI, Feishu and transcript system text, API errors and the debate itself have no language handling. Two text-matching functions, one in each repo, were run and fail silently on Chinese text.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## i18n and bilingual setup (role: i18n-bilingual)

**Bottom line.** agents_memory is close to bilingual: one error catalog, two locale files in step, a CLI text table and mail templates. agents_debate is bilingual only in its Streamlit screen labels. Its CLI, its Feishu and transcript system text, its API errors and the debate itself have no language handling. Two text-matching functions, one per repo, were run and fail silently on Chinese. **Score 5.2 / 10.**

### Scope read

AD at f6d2a8d: `gui/app.py`, `agents_debate/cli.py`, `commands.py`, `utils/display.py`, `prompts/*.py`, `nodes/moderator_node.py`, `nodes/judge_node.py`, `nodes/agent_node.py`, `providers/feishu_*.py`, `server/webhook_server.py`, `core/config.py`, both READMEs, `docs/resource_citations_zh.md`, `CLAUDE.md`. AM at 5677bdf: `extensions/memory/web/` (locales, 5 shell modules, 8 screens, guide), `cli/*.py`, `error_catalog.py`, `errors.py`, `mail.py`, `mail_templates/`, `recall_select.py`, the gateway language code, both READMEs, `tests/test_memory_web_i18n.py`.

Executed: both catalog test files (AD 3 passed, AM 39 passed), JSON and AST key diffs, and seven small probes. No server, model or network call was made.

### Measured

| Surface | Repo | Keys en / zh | Missing | Text outside the table | State |
|---|---|---|---|---|---|
| Workbench | AM | 176 / 176 | 0 | 0 in 13 JS files | bilingual |
| Error catalog | AM | 35 codes + 9 warnings | 0 | 2 overrides in `cli/auth.py` | bilingual |
| `am` CLI | AM | 32 / 32 | 0 | 20 help lines, warnings, usage errors | partly |
| Email | AM | 3 templates x 2 | 0 | none | bilingual, wrong picker |
| MCP tools | AM | 26 descriptions | n/a | English only; errors carry `message_zh` | English |
| Recall text | AM | none | n/a | 5 English fragments | zero |
| Streamlit GUI | AD | 172 / 172 | 0 | 24 (9 literals, 12 nav, 3 stance) | mostly |
| CLI, `/commands`, display | AD | none | n/a | about 99 lines (46 + 34 + 19) | zero |
| Webhook API errors | AD | none | n/a | 14 free-text `detail` strings, no codes | zero |
| Feishu and transcript system text | AD | none | n/a | about 20, some Chinese, most English | zero, mixed |
| Debate prompts | AD | none | n/a | English, no answer-language rule | zero |

Placeholders match in every table. Plurals: English shows `1 members` (`workspaces.members`); Chinese needs no plural. Dates: four Workbench screens call `toLocaleString()` with no language, so dates follow the browser, not the chosen language. Doc parity: AM `README.md` and `docs/README_zh.md` match 13 headings to 13. AD matches 24 to 24, but 8 of 9 second-level headings in `README_zh.md` are still English, and `docs/resource_citations_zh.md` has 19 lines against 225.

### What is good

- `extensions/memory/error_catalog.py` keeps code, HTTP status, CLI exit code and both texts in one row. A stable code with per-language text is the right model.
- `extensions/memory/web/i18n.js` resolves language in a tested order, and `tests/test_memory_web_i18n.py` bans Chinese characters in JS and checks key parity.
- `extensions/memory/cli/messages.py` gives `--lang`, `$AM_LANG`, `$LANG` and pads tables by CJK width.
- `extensions/memory/mail_templates/` has en and zh for all three mails.
- `tests/test_gui_localization_catalog.py` (AD) checks key and placeholder parity for the 172 GUI keys.

### Findings, worst first

1. **I18N-01 High (AD, executed)** `agents_debate/nodes/moderator_node.py:626` `words.update(re.findall(r"\w+", msg["content"].lower()))`. Chinese has no spaces, so a clause is one word. English paraphrase pair: overlap 0.71. Same pair in Chinese: 0.0. Chinese debates never stop early and report 0% overlap.
2. **I18N-02 High (AM, executed)** `extensions/memory/recall_select.py:198` `for t in _norm(text).split()`. A Chinese finding with a stored supporting source comes back as `(no provenance recorded yet)`; the English pair links correctly.
3. **I18N-03 High (AD, read)** `agents_debate/prompts/provider_rules.py:11` `return f"""[IMPORTANT RULES]:`. No rule and no config field names the answer language. Screen language and debate language are tied by accident through Chinese default role text.
4. **I18N-04 High (AD, read)** `agents_debate/nodes/moderator_node.py:203` `"💬 === Discussion Started ===",` next to `webhook_server.py:444` `被艾特，轮到他们发言` and `webhook_server.py:396` `"Command received"`. One Feishu room gets both languages.
5. **I18N-05 Medium (AM, executed)** `extensions/memory/error_catalog.py:127` `Accept-Language (by q-value) wins, then the am_ui_language cookie`. English Workbench on a Chinese browser shows `未找到。`; mails follow the browser too.
6. **I18N-06 Medium (AM, executed)** `extensions/memory/cli/__init__.py:106` `ctx = Ctx()`. With `AM_LANG=zh`, early errors and all warnings print English; the table header mixes both.
7. **I18N-07 Medium (AD, read)** `agents_debate/cli.py:108` `console.print("[bold cyan]Please enter debate topic:[/bold cyan]")`. No `--lang`, about 99 English-only lines.
8. **I18N-08 Medium (cross-repo, read)** `gui/app.py:700` `"language": _default_language(_browser_locale()),`. Choice lost on refresh; fallback is Chinese here and English in AM; keys are `中文` here and `zh` there.
9. **I18N-09 Medium (AD, read)** `gui/app.py:1217` `st.markdown(f"**🧑 你** → ...`. 24 GUI strings outside the table; the test cannot see them.
10. **I18N-10 Medium (AM, executed)** `extensions/memory/recall_select.py:364` `still_open.append(f"{f.summary} (no provenance recorded yet)")`. English fragments inside Chinese results, printed as-is by the Workbench.
11. **I18N-11 Low (AM, read)** `extensions/platform/app_routes_teams.py:134` `lang = pick_lang(request.headers.get("accept-language"), ...)`. Invite mail uses the inviter's language; `invite.zh.txt:3` says 工作区 where the product says 空间.
12. **I18N-12 Low (cross-repo, read)** AD `CLAUDE.md:37` `All documentation should be in English.` against an existing `README_zh.md` and the owner's bilingual need.

### Lead verification

| Lead | What this lens found |
|---|---|
| D1 | Confirmed. No debate API or MCP exists yet, so design both with error codes from day one. |
| D2 | Confirmed, and it matters: Chinese debate text reaches memory, where recall matching fails (I18N-02). |
| D4 | `gui/app.py` holds a 370-line text table; moving it out is the first split and the first i18n step. |
| D7 | Confirmed. The flag-only CLI has no `--lang` either. |
| D8 | Not re-run. Recall order is language-blind; the matching bug is separate. |
| M4 | Confirmed: 176 keys per locale, parity test passes. Its regex misses 8 template-literal call sites, so a new memory kind would show a raw key with tests green. |
| D10 | AM records UI-U-06, FULL-08, FULL-10, USER-10 and INTE-12 are fixed in the JS (0 literals, 0 Chinese characters). The USER-10 symptom still happens in one state (I18N-05). |

### Recommendations

1. Fix the two Chinese text-matching bugs with a two-character rule and one Chinese test each.
2. Send the Workbench language as `Accept-Language` from `web/api.js`.
3. Add `DebateConfig.language`, separate from the screen language, plus one prompt rule.
4. Create `agents_debate/i18n.py`; move the GUI table, then Feishu, transcript and CLI text.
5. Make `am` set its language before credentials and print the Chinese warnings it already has.
6. Use `en` and `zh`, an English fallback and a saved choice in both repos.
7. Return codes, not English fragments, from recall; pass the language to the date calls.
8. Rewrite AD docs rule 4 as 'English source plus zh mirror' with a heading-parity test.

### What this role would do first

Make the Workbench the first fully bilingual surface, because it is two lines away from honest. In `extensions/memory/web/api.js` line 27, add `'Accept-Language': currentLanguage()` to the request headers and import it from `i18n.js`. Errors then appear in the language the user picked, and sign-in and invite mails follow it too. Next pass the same language to the four `toLocaleString` calls. The Memory screen keeps its English recall fragments until I18N-10 lands; say so in the release note rather than call the screen done.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| agents_debate: one i18n module for every surface | One 370-line table inside gui/app.py (lines 105-474) keyed by the display names '中文' and 'English', used by the GUI only. get_text falls back to the raw key. CLI, /commands, display, webhook errors, Feishu notices, moderator and judge templates are hardcoded (about 150 lines of text, 6 of them Chinese). No language flag, env name or config field. | Files: agents_debate/i18n/__init__.py with tr(key, lang, **params) and pick_lang(); agents_debate/i18n/locales/en.json and zh.json. Key naming: surface.area.name, for example gui.nav.home, cli.prompt.topic, feishu.notice.mentioned, transcript.moderator.opening, transcript.judge.fallback_header, api.error.CONTROL_DISABLED. Two settings, kept apart: UI language (who is reading) and debate language (DebateConfig.language: auto, en, zh). How each surface picks: GUI = ?lang= in the URL, then session, then browser locale, then en. CLI = --lang, then AGENTS_DEBATE_LANG, then $LANG, then en. HTTP API = Accept-Language, then en; errors return {code, message, message_zh} like agents_memory. MCP (when built) = English tool descriptions, results carry codes, optional lang argument. Feishu notices and all transcript system text = the debate language, so one room reads one language. Email = none in this repo. Fallback rule: missing zh text uses the en text; a missing en key fails the test, never shows a raw key. Test tests/test_i18n_catalog.py fails when: key sets differ, placeholders differ, a tr() or get_text literal key is missing, a dynamic key family (stage_*, archive_*_status) lacks a member of its enum, any Chinese character sits outside locales/, or an st.* render call or console.print gets a literal sentence. | 1) Move LANGUAGES out of gui/app.py into i18n/locales/*.json with keys renamed gui.*; keep get_text as a thin wrapper (also removes 370 lines from the 2509-line file). 2) Add the 24 stray GUI strings and the AST test. 3) Add DebateConfig.language and the prompt rule. 4) Move Feishu and transcript strings. 5) Move CLI strings and add --lang. Each step ships alone. |
| agents_memory: keep the four tables, add one picker rule and close the gaps | Workbench text in extensions/memory/web/locales/en.json and zh.json (176 keys). Errors, warnings and labels in extensions/memory/error_catalog.py. CLI text in extensions/memory/cli/messages.py (32 keys). Mail in extensions/memory/mail_templates/<name>.<lang>.txt. Three different picker rules: Workbench (cookie, saved choice, browser), platform HTTP (Accept-Language, cookie), gateway (cookie only). Recall text and MCP descriptions are English only. | Do not merge the tables; each lives next to its surface and that works. Key naming stays: screen.name for the Workbench, UPPER_SNAKE codes for errors and warnings, group.name for the CLI. One picker order everywhere: explicit choice (Workbench selector sent as Accept-Language, --lang, a lang tool argument), then saved account language, then browser or $LANG, then en. Surfaces: Workbench = locales JSON and sends its language on every call. HTTP API = code plus message plus message_zh, as today. MCP = English descriptions (agents read them), errors and warnings carry both texts, recall returns codes not sentences. CLI = language set before any error can print; help text stays English and is documented as such. Email = reader's saved language, or one two-language mail when unknown. Fallback: zh falls back to en; Workbench t() falls back to the English text shipped in index.html instead of the raw key when a locale file fails to load. Tests that fail on a missing key: the existing parity test, plus (a) every dynamic key family (memory.kind.*, memory.status.*, role.*) covers its server enum (_MEMORY_KINDS, FINDING_STATUSES), because the current regex misses the 8 template-literal call sites; (b) every mail template exists in both languages with the same $params; (c) the glossary test reads all four tables. | 1) Two-line Accept-Language header in web/api.js. 2) Ctx language before credentials and message_zh warnings in the CLI. 3) Chinese-aware _tokens in recall_select.py. 4) The three extra tests. 5) Recall codes. 6) Saved account language for mail (needs a column; do it last). |
| Cross-repo language contract | Each repo invented its own names ('中文'/'English' against 'zh'/'en'), its own fallback (Chinese against English) and its own error shape (free text against a catalog). Debate text is written to memory with no language mark. | One short page, the same in both repos: codes are en and zh only (zh-Hans, zh-CN, zh-TW all map to zh); fallback is en; errors are {code, message, message_zh}; a debate records its language, and the debate-to-memory seam passes it as investigation metadata so recall and the Workbench can label it. | Write docs/architecture/language-contract.md in agents_memory and link it from agents_debate. Rename the two GUI table keys. Add 'language' to the debate export JSON and to the metadata dict the memory seam already sends. |
| Debate language as a first-class setting | Not a setting. The model decides, nudged by Chinese default role text that the GUI picks from the screen language (gui/app.py:1316). | DebateConfig.language (auto, en, zh) flows to: the debater rule block (one extra line), the moderator opening, mention notices, the judge prompt and fallback summary, Feishu notices, the export JSON, and the memory seam. The GUI shows it as its own select on the Configure page, with default 'auto'. | One field, one prompt line, one select, one CLI flag (--debate-lang), two tests: the rule line appears for zh, and auto picks zh for a topic with Chinese characters. |
| One Chinese-aware tokenizer rule in both repos | agents_debate/nodes/moderator_node.py:626 and extensions/memory/recall_select.py:198 each split on spaces or word runs and only work for English. | The same small rule in both: Latin words as today, plus overlapping two-character pairs for every run of Chinese characters. No new dependency (no jieba). | Six lines in each file and one Chinese test case in each test suite. Do not share code across repos; the rule is small enough to copy. |

## Keys this role needs (names only)

- `AGENTS_MEMORY_TEST_QA_DSN`: The 1155 database-backed agents_memory tests, including the invite and sign-in-link mail paths that choose a language.
- `MAIL_BACKEND, MAIL_FROM and RESEND_API_KEY (or SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD)`: Sending real invite, magic-link and reset mails to check the English and Chinese versions end to end.
- `FEISHU_APP_ID_1..4, FEISHU_APP_SECRET_1..4, FEISHU_GROUP_CHAT_ID`: Seeing the moderator, judge and notice messages in a real Feishu group in each language.
- `FEISHU_VERIFICATION_TOKEN_1..4 and DEBATE_CONTROL_TOKEN`: Calling the webhook and control routes to check error codes and error text.
- `AGENTS_MEMORY_DSN`: A Chinese debate written into memory and recalled, to prove I18N-02 is fixed on the real path.
- `MODERATOR_LLM_PROVIDER and MODERATOR_LLM_API_KEY (optional)`: Checking that the LLM judge summary follows the debate language; without it only the template path is tested.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| I18N-01 | **[Correction]** High → Medium | The defect is real and I reproduced it. ModeratorNode.round_overlap on a single paraphrase pair: English 0.79, Chinese 0.0; Chinese with one character added 0.33. On a three-speaker round repeated with small rewording: English 0.848, Chinese 0.375. No test covers a Chinese pair (tests/test_termination_validation.py has no Chinese text). Severity is overstated for two measured reasons. (1) The same near-verbatim English round scores 0.848, still under the 0.85 threshold, and the stop needs idle_rounds=2 such rounds in a row, so the heuristic stop rarely fires in English either; the claimed extra paid rounds for Chinese are a small difference, bounded by max_rounds (default 5). (2) With punctuation, real Chinese text scores low but not 0% (0.22 to 0.38 in my runs), so the '0%' on the result page is overstated. What remains is a diagnostic number that is systematically too low for Chinese and a stop that cannot fire for Chinese: no data loss, no broken flow. The proposed fix (two-character pairs for Chinese runs) is small and worth doing. |
| I18N-02 | **[Correction]** High → Medium | The tokenizer defect is real and reproduced: _relatedness gives (0, 0.33) for an English paraphrase pair and None for the Chinese pair, and select_salient then lists the Chinese finding as '(no provenance recorded yet)'. But the stated failure scenario (a Chinese debate writes findings and sources, recall says no provenance) does not happen. agents_debate writes the finding and every citation with the same text: agents_debate/nodes/agent_node.py:54 record_finding(claim=response[:500]) and :69 record_citation(claim=response[:500]). Identical text hits the exact tier (I ran it: Chinese exact gives (2, 1.0); Chinese containment gives tier 1), so the link is made in any language. I replayed that write shape with a 500-character Chinese speech: the source is linked. Separately, the debate always stores stance 'uncertain' (agents_debate/utils/memory.py:386), so recall shows '(only uncertain/contradicting evidence)' in English and Chinese alike; that is a different issue, not a language one. The remaining exposure is a direct MCP, HTTP or CLI writer who records a Chinese claim reworded from the finding. That is a real gap in a text-matching heuristic, not wrong behavior on the documented debate-to-memory path. |
| I18N-03 | **[Correction]** High → Medium | The facts hold. grep for language, Chinese, English, locale outside gui/ finds no config field; the six rules at provider_rules.py:11-17 name no language; core/config.py:85 has default="辩论参与者"; gui/app.py:1316 reads DEFAULT_AGENTS[lang_code]. The severity does not hold. This is a missing option, not wrong behavior: nothing in README or docs/api.md promises a debate language control (README.md:67 promises a bilingual Streamlit UI only). Levers exist today: the topic and brief text, the per-agent role, and the per-agent system_prompt and system_rules fields (core/config.py:93 and :98) all reach the debater prompt, so a caller can state the language. The 'transcript can mix both languages' outcome is a prediction about model behavior; no run shows it and I was not allowed to call a model. The always-English fallback judge summary is true and is covered by I18N-04. A missing explicit setting with working levers is design debt. |
| I18N-04 | **[Correction]** High → Medium | Every quoted line exists at the stated line: moderator_node.py:203, webhook_server.py:396 and :444 (also :434), agent_node.py:212 (also :246), judge_node.py:58, feishu_longpoll_client.py:422 and :450. The opening is sent to Feishu (moderator_node.py:237 self._send_to_feishu(announcement)) and stored as a moderator message; the mention notices become interrupt messages in the transcript. No agents_debate/i18n module or tr() helper exists. So the finding is true. It is not High on the given scale: the debate runs, nothing is lost and no documented promise is broken (the README promises a bilingual UI, and gui/app.py has a LANGUAGES table for it). Mixed-language system notices are design debt on the way to a bilingual product. The duplicate notice strings in webhook_server.py and feishu_longpoll_client.py are a fair cleanup target. |
