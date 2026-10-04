# 14 · First-time User

**Score: 4.0** (September: 4.0; the critic argues 5.0 is the internally consistent number — the GUI works, the harshest deductions are inherited from other roles) · Findings USR-01…USR-08 · Skeptic verdicts: USR-01 merged into the confirmed private-repo Critical; USR-02 merged into the confirmed python-floor High.

## A stranger's night with agents_debate

I found the repo at 23:00 and wanted exactly one debate before bed. Here is the walk, as it actually happens.

**README (minutes 0-3).** The README is attractive and honest-looking: badges for Python 3.11+, LangGraph, Claude Code; a comparison table against AutoGen/CAMEL/ChatDev/MetaGPT; screenshots; a Mermaid diagram. The pitch is crisp — "they give you the parts, agents_debate gives you the debate." Fine.

**Clone (minute 3, first stop).** `git clone https://github.com/yalotein/agents_debate.git` → `Repository not found` (README.md:112). The repo is private and there is no release or tag to fall back on. Tonight ends here unless I already have access. Everything below assumes that gets fixed, because I did have access and kept walking.

**Install (minutes 3-12).** Python 3.11 on my laptop; `pip install -r requirements.txt` runs and resolves — this path is fine on 3.11 (the repo's own venv proves it). But the project also says (Deployment) `pip install, one command`, and that command refuses me: `requires-python = ">=3.13"` (pyproject.toml:10 — the lead reproduced the exact pip error). installation.md:7 tells me 3.13 is required; installation.md:81 tells me any 3.11+ works. Three documents, three answers. I shrug and use requirements.txt.

**Verify (minute 12).** `claude --version` prints a version. Step passed — except the prerequisite text said "installed and logged in", and `--version` proves nothing about login. This will bite later: a stale session means every debater fails at runtime with no upfront check.

**GUI (minute 13).** `streamlit run gui/app.py --server.port 8501` — works (verified: HTTP 200 on a spare port). First impression: the interface is in Chinese (`"language": "中文"` is the default, gui/app.py:373). The language toggle exists, in the sidebar, and once flipped the EN strings are genuinely complete — 106/106 key parity between the language tables (critic-verified). But an English README funneling users into a Chinese-first screen is a paper cut the "bilingual" badge doesn't advertise.

**The debate (minute 15 → much later).** I type a topic and press 🚀. The engine runs — moderator routing, rounds, streamed bubbles with sources in expanders. It is genuinely the product promised. Two honesty gaps though: (1) nothing tells me how long a 4-agent × 3-round debate of full CLI sessions with web research takes; "in 3 minutes" (README.md:16) is the *video's* length, and the first live run can dwarf it while I wonder if it hung. (2) If I had gone headless per the README details block (`python examples/quick_start.py`), the script hardcodes `AI_PROVIDER = AIProvider.MINIMAX` and pulls `MINIMAX_API_KEY` (examples/quick_start.py:59,82) — the "no LLM API keys needed" claim (README.md:106) is true only for the debaters; the judge silently degrades to a template conclusion (see the feature file: all 56 real archives end in the template) with a console warning I nearly missed.

**Feishu (not tonight).** The UI's Feishu page is a good idea — live status of bots and chat id — and the guide link works. But debugging long-poll via LONGPOLL_STATUS.md sends me to `examples/check_feishu_setup.py` and `examples/test_feishu_api.py` that don't exist, and a doubled path on line 43. For an optional feature that is fine; it just isn't tonight's path.

**Privacy note.** `.env.example:17` ships a private API-gateway hostname as the `MINIMAX_BASE_URL` default (also hardcoded as the client default in `agents_debate/utils/llm.py:212`; value redacted, see the security file). A public template inviting strangers to point keys at someone's personal proxy is both a leak and a trust problem.

**After the debate.** Results land in `outputs/debate_*.json` and the Results page lists them — as long as I launched Streamlit from the repo root (launch from elsewhere and the archive list silently empties; see the fullstack file, FS-04). Refresh mid-debate reattaches and the stream continues — genuinely good.

## The first three minutes, rewritten as they should be

1. `git clone https://github.com/yalotein/agents_debate.git && cd agents_debate` — repo public, or a release tarball linked when private.
2. `pip install -r requirements.txt` — with one pinned floor (3.11 *or* 3.13) stated identically in README badge, README prerequisites, installation.md, CONTRIBUTING, and pyproject (`requires-python`).
3. `claude` login check (e.g. `claude -p hi` once) — a check that actually verifies the thing the debates depend on — followed by `streamlit run gui/app.py` and a UI that opens in my language, with a one-line hint: "first debate takes ~N minutes; set MODERATOR_LLM_* for LLM-judged conclusions."

That version costs the project about ten lines of doc/text and one pyproject line, and converts a 4.0 night into a 7+ one.

## What this role would do first

Make the repository cloneable — flip it public or cut a v0.1.0 release — because every other fix is invisible to a stranger until `git clone` succeeds. Second, align the Python floor across README badge, prerequisites, installation.md, CONTRIBUTING, and pyproject, since that is the very next command a new user types. Only then would I touch quick_start's hardcoded provider and the .env.example endpoint, and rerun the three-minute happy path end to end before bed.
