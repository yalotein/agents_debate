from pathlib import Path


def test_gui_container_syncs_locked_gui_dependencies_without_shipping_uv():
    root = Path(__file__).resolve().parents[1]
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    streamlit_config = (root / ".streamlit" / "config.toml").read_text(encoding="utf-8")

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
    assert "uv sync --locked --no-default-groups --extra gui" in dockerfile
    assert 'ENV PATH="/app/.venv/bin:$PATH"' in dockerfile
    assert "STREAMLIT_BROWSER_GATHER_USAGE_STATS=false" in dockerfile
    assert "COPY .streamlit/ ./.streamlit/" in dockerfile
    assert "[browser]\ngatherUsageStats = false" in streamlit_config
    # The GUI has no sign-in: a bare `streamlit run` binds loopback; only the
    # container listens wider, behind a loopback-only published port.
    assert "[server]\n" in streamlit_config
    assert 'address = "127.0.0.1"' in streamlit_config
    assert '"--server.address", "0.0.0.0"' in dockerfile
    assert 'pip install --no-cache-dir ".[gui]"' not in dockerfile
    assert "apt-get update" not in dockerfile
    assert "apt-get install" not in dockerfile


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
