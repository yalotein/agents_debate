# GUI SHELL ONLY - this image cannot run a debate.
#
# Debaters are Claude Code CLI sessions and the CLI is not installed here, so
# the GUI's Start button stays disabled inside the container. Use the pip path
# in the README. Making this image real needs Node plus
# @anthropic-ai/claude-code, a mounted credential volume, and the FEISHU_*_1..4
# variable names in docker-compose.yml. Tracked in docs/issues/.

# Alpine, not Debian slim: on 2026-11-21 the newest trixie slim still carried
# 13 unfixed HIGH OS CVEs; Alpine 3.24 scanned clean.
FROM python:3.13-alpine@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e

LABEL maintainer="Agent Debate Team" \
      version="0.1.0" \
      description="Agent Debate - GUI shell only; debaters need the Claude Code CLI"

# Set working directory
WORKDIR /app

# Copy application files and the lock manifest, then install the GUI extra
# from the same committed dependency lock used by CI.
COPY agents_debate/ ./agents_debate/
COPY gui/ ./gui/
COPY .streamlit/ ./.streamlit/
COPY pyproject.toml uv.lock README.md ./
# Sync the locked runtime dependencies. All packages for the supported Linux
# target have wheels, and the project is pure Python, so no compiler or apt
# mutation is needed. Mount uv only for the build so it is not shipped in the
# GUI runtime image.
RUN --mount=from=ghcr.io/astral-sh/uv:0.12.17@sha256:10787c682e4184e4f290de1171fd4703dc63de99221f10fe1c99002ce7fa9acc,source=/uv,target=/bin/uv \
    UV_LINK_MODE=copy UV_NO_CACHE=1 uv sync --locked --no-default-groups --extra gui

ENV PATH="/app/.venv/bin:$PATH" \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Create output directory
RUN mkdir -p /app/outputs

# Create non-root user
# Pinned: docker-compose.yml mounts the home tmpfs with these ids (999 is
# Alpine's ping group).
RUN addgroup -S -g 10001 appuser && \
    adduser -S -u 10001 -G appuser appuser && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose Streamlit default port
EXPOSE 8501

# Health check: python only; the base does not ship curl
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"]

# Run Streamlit app. Inside the container it listens on every interface so the
# published port works; docker-compose.yml publishes it on host loopback only.
ENTRYPOINT ["streamlit", "run"]
CMD ["gui/app.py", "--server.headless", "true", "--server.address", "0.0.0.0", "--server.port", "8501"]
