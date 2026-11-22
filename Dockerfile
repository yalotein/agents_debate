# The debate API and the web app (`agents-debate serve`). No runner: the agent
# CLIs are not installed here, so debates start but only a runner on a host
# with a logged-in CLI plays them (`agents-debate runner`). The runner image is
# plan Wave 10.
#
# Build the web app first; the image copies the built files:
#   pnpm -C web install --frozen-lockfile && pnpm -C web build
#
# Settings at run time, never in the image: AD_DSN and
# AD_PLATFORM_URL (docs/usage/secrets.md).

# Alpine, not Debian slim: on 2026-11-21 the newest trixie slim still carried
# 13 unfixed HIGH OS CVEs; Alpine 3.24 scanned clean.
FROM python:3.13-alpine@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e

LABEL maintainer="Agent Debate Team" \
      version="0.1.0" \
      description="Agent Debate - the API and the web app; debates are played by a runner elsewhere"

WORKDIR /app

# The application, the lock manifest and the built web app; the server extra is
# installed from the same committed dependency lock the gate checks.
COPY agents_debate/ ./agents_debate/
COPY pyproject.toml uv.lock README.md ./
COPY web/dist/ ./web/dist/
# All packages for the supported Linux target have wheels, and the project is
# pure Python, so no compiler or apk mutation is needed. Mount uv only for the
# build so it is not shipped in the runtime image.
RUN --mount=from=ghcr.io/astral-sh/uv:0.12.17@sha256:10787c682e4184e4f290de1171fd4703dc63de99221f10fe1c99002ce7fa9acc,source=/uv,target=/bin/uv \
    UV_LINK_MODE=copy UV_NO_CACHE=1 uv sync --locked --no-default-groups --extra server

ENV PATH="/app/.venv/bin:$PATH"

# Create non-root user
# Pinned: docker-compose.yml mounts the home tmpfs with these ids (999 is
# Alpine's ping group).
RUN addgroup -S -g 10001 appuser && \
    adduser -S -u 10001 -G appuser appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8010

# Health check: python only; the base does not ship curl
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8010/health')"]

# Inside the container it listens on every interface so the published port
# works; docker-compose.yml publishes it on host loopback only.
ENTRYPOINT ["agents-debate", "serve"]
CMD ["--host", "0.0.0.0", "--port", "8010"]
