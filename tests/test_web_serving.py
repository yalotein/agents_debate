"""``agents-debate serve`` serves the built web app on the API's origin (design 10 section 1, 20
section 4.1, 12 section 5): files as they are, ``index.html`` for the app's own routes, the CSP and
the two other headers on every answer, and nothing that shadows or leaks past the API."""

from pathlib import Path
import re

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from agents_debate.faces.webapp import HEADERS
from agents_debate.identity import Platform
from tests.test_error_envelope import closed_port

INDEX = "<!doctype html><title>app</title>"
WEB_ROOT = Path(__file__).resolve().parents[1] / "web"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("dist")
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    (root / "theme-init.js").write_text(
        (WEB_ROOT / "public" / "theme-init.js").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (root / "assets").mkdir()
    (root / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (root / "docs" / "usage").mkdir(parents=True)
    (root / "docs" / "usage" / "feishu-bridge.md").write_text("# The Feishu bridge\n", "utf-8")
    (root.parent / "secret.txt").write_text("not served", encoding="utf-8")
    return root


@pytest.fixture(scope="module")
def client(built):
    app = create_app(Platform(f"http://127.0.0.1:{closed_port()}"), web=built)
    with TestClient(app) as c:
        yield c


def assert_headers(response):
    for name, value in HEADERS.items():
        assert response.headers[name] == value, name


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/signin",
        "/w/team_1/members",
        "/w/team_1/integrations/feishu",
        "/workbench",
        "/invites/abc",
        "/no/such/page",
    ],
)
def test_app_routes_get_index_with_the_security_headers(client, path):
    response = client.get(path)
    assert response.status_code == 200 and response.text == INDEX
    assert response.headers["content-type"].startswith("text/html")
    assert_headers(response)


def test_built_files_are_served_as_they_are(client):
    response = client.get("/assets/app.js")
    assert response.status_code == 200 and response.text == "console.log(1)"
    assert_headers(response)


def test_a_markdown_guide_is_read_in_the_browser_not_downloaded(client):
    """The Feishu page links ``docs/usage/feishu-bridge.md`` from the build: plain text, no attachment."""
    response = client.get("/docs/usage/feishu-bridge.md")
    assert response.status_code == 200 and response.text == "# The Feishu bridge\n"
    assert response.headers["content-type"].startswith("text/plain")
    assert "attachment" not in response.headers.get("content-disposition", "")
    assert_headers(response)


@pytest.mark.parametrize(
    "path", ["/../secret.txt", "/assets/../../secret.txt", "/%2e%2e/secret.txt"]
)
def test_no_file_outside_the_build(client, path):
    assert "not served" not in client.get(path).text


@pytest.mark.parametrize(
    "path", ["/ad/v1/no-such-route", "/ad", "/am/v1/me", "/ad/v1/w/me/nothing"]
)
def test_api_paths_stay_json_not_found(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_api_and_transport_routes_are_not_shadowed(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "paths" in client.get("/openapi.json").json()
    assert client.get("/ad/v1/meta").json()["service"] == "agents-debate"


def test_without_a_build_there_is_no_app(tmp_path):
    app = create_app(Platform(f"http://127.0.0.1:{closed_port()}"), web=tmp_path)
    with TestClient(app) as c:
        assert c.get("/").status_code == 404


def test_theme_init_is_served_same_origin_with_strict_csp_and_no_inline_script(client):
    response = client.get("/theme-init.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert "dataset.theme" in response.text
    assert_headers(response)
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert "unsafe-inline" not in response.headers["content-security-policy"]
    html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", html, flags=re.S | re.I)
    assert scripts and all(body.strip() == "" and "src=" in attrs for attrs, body in scripts)
    head = re.search(r"<head>(.*?)</head>", html, flags=re.S | re.I).group(1)
    assert head.lstrip().startswith('<script src="/theme-init.js"></script>')


def test_meta_exposes_validated_memory_public_url(client, monkeypatch):
    monkeypatch.delenv("AD_MEMORY_PUBLIC_URL", raising=False)
    assert client.get("/ad/v1/meta").json()["memory_public_url"] is None

    monkeypatch.setenv("AD_MEMORY_PUBLIC_URL", "https://memory.example.test/")
    assert client.get("/ad/v1/meta").json()["memory_public_url"] == "https://memory.example.test"

    monkeypatch.setenv("AD_MEMORY_PUBLIC_URL", "javascript:alert(1)")
    assert client.get("/ad/v1/meta").json()["memory_public_url"] is None

    # User information is a credential, and this route needs none: it is never published.
    for with_user in (
        "https://viewer:throwaway@memory.example.test/",
        "https://viewer@memory.example.test/",
        "https://:throwaway@memory.example.test/",
    ):
        monkeypatch.setenv("AD_MEMORY_PUBLIC_URL", with_user)
        assert client.get("/ad/v1/meta").json()["memory_public_url"] is None, with_user
