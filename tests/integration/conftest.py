"""A team of two people and the API in process, shared by the pull-seat tests (tier 2)."""

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from tests.service.support import join, new_team, person


@pytest.fixture(scope="module")
def room():
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with TestClient(create_app()) as api:
        yield api, a, b, team
