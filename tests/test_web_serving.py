"""``agents-debate serve`` serves the built web app on the API's origin (design 10 section 1, 20
section 4.1, 12 section 5): files as they are, ``index.html`` for the app's own routes, the CSP and
the two other headers on every answer, and nothing that shadows or leaks past the API."""

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from agents_debate.faces.webapp import HEADERS
from agents_debate.identity import Platform
from tests.test_error_envelope import closed_port

INDEX = "<!doctype html><title>app</title>"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("dist")
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    (root / "assets").mkdir()
    (root / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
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
    "path", ["/", "/signin", "/w/team_1/members", "/workbench", "/invites/abc", "/no/such/page"]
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
