# GUI SHELL ONLY - this image cannot run a debate.
#
# Debaters are Claude Code CLI sessions and the CLI is not installed here, so
# the GUI's Start button stays disabled inside the container. Use the pip path
# in the README. Making this image real needs Node plus
# @anthropic-ai/claude-code, a mounted credential volume, and the FEISHU_*_1..4
# variable names in docker-compose.yml. Tracked in docs/issues/.

FROM python:3.13-slim

LABEL maintainer="Agent Debate Team" \
      version="0.1.0" \
      description="Agent Debate - GUI shell only; debaters need the Claude Code CLI"

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        gcc \
        g++ \
        && rm -rf /var/lib/apt/lists/*

# Copy application files, then install the package with the gui extra
# (streamlit included; pyproject.toml is the single dependency source)
COPY agents_debate/ ./agents_debate/
COPY gui/ ./gui/
COPY pyproject.toml README.md ./
RUN pip install --no-cache-dir ".[gui]"

# Create output directory
RUN mkdir -p /app/outputs

# Create non-root user
RUN groupadd -r appuser && \
    useradd -r -g appuser appuser && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose Streamlit default port
EXPOSE 8501

# Health check: python only; the slim base does not ship curl
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"]

# Run Streamlit app
ENTRYPOINT ["streamlit", "run"]
CMD ["gui/app.py", "--server.headless", "true", "--server.port", "8501"]
