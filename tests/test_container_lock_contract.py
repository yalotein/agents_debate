from pathlib import Path


def test_api_container_syncs_locked_server_dependencies_without_shipping_uv():
    root = Path(__file__).resolve().parents[1]
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")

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
    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"127.0.0.1:8010:8010"' in compose


def test_app_user_ids_match_the_compose_home_tmpfs():
    """Review F11: Alpine's adduser -S picked uid 100/gid 101; they must match the compose tmpfs."""
    import re

    root = Path(__file__).resolve().parents[1]
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    home = re.search(r"/home/appuser:\S*uid=(\d+),gid=(\d+)", compose)

    assert home is not None
    assert f"addgroup -S -g {home.group(2)} appuser" in dockerfile
    assert f"adduser -S -u {home.group(1)} -G appuser appuser" in dockerfile
