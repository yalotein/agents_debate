# Two images from one file (docs/DEPLOYMENT.md, section Docker):
#
#   docker build -t agents-debate .                          the API and the web app
#   docker build --target runner -t agents-debate-runner .   the runner, with the Claude Code CLI
#
# The API image (`agents-debate serve`) never starts a debater. The runner image
# (`agents-debate runner`) plays queued debates and opens no port. Build the web app
# first for the API image; it copies the built files:
#   pnpm -C web install --frozen-lockfile && pnpm -C web build
#
# Settings at run time, never in an image (docs/usage/secrets.md): the API takes
# AD_DSN and AD_PLATFORM_URL; the runner takes AD_RUNNER_DSN and the CLI's headless
# login, CLAUDE_CODE_OAUTH_TOKEN (or ANTHROPIC_AUTH_TOKEN with ANTHROPIC_BASE_URL, or a
# mounted CLAUDE_CONFIG_DIR; ruling F18).

# Alpine, not Debian slim: on 2026-11-21 the newest trixie slim still carried
# 13 unfixed HIGH OS CVEs; Alpine 3.24 scanned clean.
FROM python:3.13-alpine@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e AS base

LABEL maintainer="Agent Debate Team" \
      version="0.1.0"

WORKDIR /app

# The application and the lock manifest; the server extra is installed from the
# same committed dependency lock the gate checks.
COPY agents_debate/ ./agents_debate/
COPY pyproject.toml uv.lock README.md ./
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
    chmod 0700 /home/appuser

# The Claude Code CLI: its native musl build from the npm registry, pinned by version and
# by the registry's sha512 per architecture. No Node in the image; nothing else is kept.
# Starts from the pinned Alpine base, not `base`, so Python edits never bust the CLI cache.
FROM python:3.13-alpine@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e AS claude-cli
ARG TARGETARCH
RUN case "$TARGETARCH" in \
      amd64) a=x64 sum=3a776e4923d8d5be7d140f234dbab6d18d57903515d12d4e572bd804db2511ba57efd3fcd4917b221e25818bc32a21679d2bfbe73e0abfaa8b1390d0aa88185c ;; \
      arm64) a=arm64 sum=35e99f793a99df4b500e101eba66600d8a17e1ec2100790dddd6dcb32be581bfb2be929495c62ee41a2bf0af83bb96b319edeecbdb1fb652716c6853b0247bcc ;; \
      *) echo "no Claude Code build for $TARGETARCH" >&2; exit 1 ;; \
    esac && \
    wget -qO /tmp/cli.tgz "https://registry.npmjs.org/@anthropic-ai/claude-code-linux-$a-musl/-/claude-code-linux-$a-musl-2.1.330.tgz" && \
    echo "$sum  /tmp/cli.tgz" | sha512sum -c - && \
    tar -xzf /tmp/cli.tgz -C /tmp package/claude && \
    install -m 0755 /tmp/package/claude /claude

# The runner. Debaters run in scratch folders under /tmp; the CLI keeps its state in the
# home folder. Run it read-only with tmpfs on both (docker-compose.yml, service runner).
FROM base AS runner
LABEL description="Agent Debate - the runner: plays queued debates on the Claude Code CLI"
COPY --from=claude-cli /claude /usr/local/bin/claude
USER appuser
ENTRYPOINT ["agents-debate", "runner"]
CMD ["--kinds", "claude_code"]

# The API and the web app: the default target, so it stays last.
FROM base AS api
LABEL description="Agent Debate - the API and the web app; debates are played by a runner"
COPY web/dist/ ./web/dist/
USER appuser

EXPOSE 8010

# Health check: python only; the base does not ship curl
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8010/health')"]

# Inside the container it listens on every interface so the published port
# works; docker-compose.yml publishes it on host loopback only.
ENTRYPOINT ["agents-debate", "serve"]
CMD ["--host", "0.0.0.0", "--port", "8010"]
