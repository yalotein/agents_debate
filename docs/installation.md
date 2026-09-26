# Installation Guide

Detailed installation instructions for agents_debate. For a quick start, see the [main README](../README.md).

## Requirements

- **Python 3.13** — `psycopg2-binary` 2.9.9 has no 3.13 wheel; this repo pins 2.9.11. In the `agents_home` checkout, create the conda env from `environment.yml` instead of a virtualenv.
- **Claude Code CLI** (`claude`) — debate agents are driven through the Claude Code CLI as full agent backends. No LLM API keys are required for debate participants. Install: https://claude.ai/code
- Optional:
  - **Feishu (Lark) apps** — for running debates in Feishu groups
  - **agents_memory** — for persistent shared memory across debates

## Standard Installation

```bash
# 1. Clone the repository
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env if you want Feishu / agents_memory integration
# (a plain debate works with no extra configuration)

# 4. Verify the Claude Code CLI is available
claude --version

# 5. Run a quick debate
python examples/quick_start.py
```

## GUI

The web UI is built with Streamlit:

```bash
streamlit run gui/app.py --server.port 8501
# Open http://localhost:8501
```

GUI pages:
- **Setup** — enter a topic, pick agent count, rounds, and advanced options (research, structured output)
- **Live** — real-time debate stream with pause/resume/stop and @mention human-in-the-loop
- **Result** — full transcript, conclusion, consensus score, JSON export

## Docker (not supported yet)

`docker compose up` starts the Streamlit shell, but the image does not
install the Claude Code CLI, so no debate can run: the GUI disables Start
when `claude --version` fails. The healthcheck also calls `curl`, which the
slim base image does not ship.

Use the pip path above. Making the image real means installing Node and
`@anthropic-ai/claude-code`, mounting the CLI's credentials, replacing the
healthcheck, and correcting the Feishu variable names in
`docker-compose.yml`; tracked in [issues](issues/README.md).

## Optional: agents_memory (shared memory)

```bash
pip install sqlalchemy "psycopg[binary]"
# make agents_memory importable (either)
pip install -e /path/to/agents_memory      # option A
export PYTHONPATH=/path/to/agents_memory   # option B

# point at your agents_memory Postgres
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:<pw>@<host>:5432/postgres' >> .env
```

Auto-enabled when `AGENTS_MEMORY_DSN` is present; debates run unchanged if the database is unreachable. Full guide: [agents_memory_integration.md](agents_memory_integration.md).

## Optional: Feishu group debates

Create Feishu apps (one per debate bot), then set `FEISHU_APP_ID_1` … `FEISHU_APP_SECRET_1` etc. in `.env`. Complete walkthrough with screenshots-level detail: [feishu_setup_guide.md](feishu_setup_guide.md). Mention/interrupt behavior is documented in [FEISHU_MENTION_GUIDE.md](FEISHU_MENTION_GUIDE.md).

## Environment notes

- The historical conda environment (`agents_debate`) and package pins are described in [ENVIRONMENT.md](../ENVIRONMENT.md). Any Python 3.11+ environment with `requirements.txt` installed works.
- `HOW_TO_DEBATE.md` in `examples/` walks through CLI usage interactively.
