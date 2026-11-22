"""Container lock, runner image, and compose hardening contracts (F11, F18, RC-23)."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _stages(dockerfile: str) -> list[tuple[str, str]]:
    """Return ``[(stage_name, stage_body), ...]`` in order from a multi-stage Dockerfile."""
    parts = re.split(r"(?m)^FROM\s+", dockerfile)
    stages = []
    for part in parts[1:]:
        header = part.splitlines()[0]
        match = re.search(r"\bAS\s+([a-zA-Z0-9_.-]+)", header)
        stages.append((match.group(1) if match else "", "FROM " + part))
    return stages


def test_api_container_syncs_locked_server_dependencies_without_shipping_uv():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert (
        "FROM python:3.13-alpine@sha256:"
        "9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e" in dockerfile
    )
    assert "COPY pyproject.toml uv.lock README.md ./" in dockerfile
    assert (
        "from=ghcr.io/astral-sh/uv:0.12.17@sha256:"
        "10787c682e4184e4f290de1171fd4703dc63de99221f10fe1c99002ce7fa9acc,source=/uv,target=/bin/uv"
        in dockerfile
    )
    assert "uv sync --locked --no-default-groups --extra server" in dockerfile
    assert 'ENV PATH="/app/.venv/bin:$PATH"' in dockerfile
    # The API listens wider only inside the container, behind a loopback-only published port.
    assert 'ENTRYPOINT ["agents-debate", "serve"]' in dockerfile
    assert '"--host", "0.0.0.0"' in dockerfile
    assert "apt-get" not in dockerfile and "apk add" not in dockerfile
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"127.0.0.1:8010:8010"' in compose


def test_app_user_ids_match_the_compose_home_tmpfs():
    """Review F11: Alpine's adduser -S picked uid 100/gid 101; they must match every compose tmpfs."""
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))

    for name in ("agents-debate", "agents-debate-runner"):
        tmpfs = compose["services"][name]["tmpfs"]
        home = next(
            (
                m
                for entry in tmpfs
                if (m := re.search(r"/home/appuser:\S*uid=(\d+),gid=(\d+)", entry))
            ),
            None,
        )
        assert home is not None, name
        assert f"addgroup -S -g {home.group(2)} appuser" in dockerfile
        assert f"adduser -S -u {home.group(1)} -G appuser appuser" in dockerfile


def test_runner_stage_ships_pinned_claude_cli_as_non_root_without_ports_or_secrets():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    stages = _stages(dockerfile)
    by_name = dict(stages)

    assert [name for name, _ in stages] == ["base", "claude-cli", "runner", "api"]

    cli_stage = by_name["claude-cli"]
    assert re.search(r"amd64\)\s+a=x64\s+sum=[0-9a-f]{128}\b", cli_stage)
    assert re.search(r"arm64\)\s+a=arm64\s+sum=[0-9a-f]{128}\b", cli_stage)
    assert "sha512sum -c -" in cli_stage
    assert re.search(r"claude-code-linux-\$a-musl-\d+\.\d+\.\d+\.tgz", cli_stage)
    assert "npm install" not in cli_stage

    runner_stage = by_name["runner"]
    assert "COPY --from=claude-cli /claude /usr/local/bin/claude" in runner_stage
    assert "USER appuser" in runner_stage
    assert 'ENTRYPOINT ["agents-debate", "runner"]' in runner_stage
    assert 'CMD ["--kinds", "claude_code"]' in runner_stage
    assert "EXPOSE" not in runner_stage
    assert "web/dist" not in runner_stage

    api_stage = by_name["api"]
    assert "USER appuser" in api_stage
    assert "/usr/local/bin/claude" not in api_stage

    # No secrets or model API keys may be baked into any stage or sent in the build context.
    active_lines = [line for line in dockerfile.splitlines() if not line.lstrip().startswith("#")]
    active = "\n".join(active_lines)
    forbidden = (
        "AD_DSN",
        "AD_RUNNER_DSN",
        "AD_SECRET_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "secrets.env",
    )
    for token in forbidden:
        assert token not in active, f"secret or runtime setting leaked into Dockerfile: {token}"

    dockerignore = set((ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines())
    assert {".env", ".env.local", "secrets.env", "secrets.*.env"} <= dockerignore


def test_compose_hardens_both_api_and_runner_services():
    compose_text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    compose = yaml.safe_load(compose_text)
    assert "ANTHROPIC_API_KEY" not in compose_text and "OPENAI_API_KEY" not in compose_text

    services = compose["services"]
    for name, target in (("agents-debate", "api"), ("agents-debate-runner", "runner")):
        svc = services[name]
        assert svc["build"]["target"] == target
        assert svc["read_only"] is True
        assert svc["cap_drop"] == ["ALL"]
        assert "no-new-privileges:true" in svc["security_opt"]
        assert "env_file" not in svc
        tmpfs = svc["tmpfs"]
        assert any(e.startswith("/tmp:") and "noexec" in e and "nosuid" in e for e in tmpfs), name
        assert any(
            e.startswith("/home/appuser:") and "noexec" in e and "nosuid" in e and "mode=0700" in e
            for e in tmpfs
        ), name
        # Every secret/login env entry must be name-only (passed from host shell, never inline).
        for item in svc["environment"]:
            if "=" in item:
                assert (
                    item == "PYTHONUNBUFFERED=1"
                ), f"unexpected inline env value in {name}: {item}"

    api = services["agents-debate"]
    assert api["ports"] == ["127.0.0.1:8010:8010"]
    assert "AD_RUNNER_DSN" not in api["environment"]
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in api["environment"]

    runner = services["agents-debate-runner"]
    assert "ports" not in runner
    runner_env = set(runner["environment"])
    assert {
        "AD_RUNNER_DSN",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "CLAUDE_CONFIG_DIR",
    } <= runner_env
    assert not {"AD_DSN", "AD_MIGRATE_DSN", "AD_PLATFORM_URL", "AGENTS_MEMORY_API_KEY"} & runner_env
