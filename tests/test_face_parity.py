"""Face parity on the built artefacts (plan row 4.5; design 20 section 8.1).

Reads ``CAPS``, the real OpenAPI document (``create_app().openapi()`` and the app's routes),
the real MCP tool list (``tools/list`` on the server object, over an in-memory session) and
the real argparse tree (``build_parser()``), and checks each against the capability's request
model. Then the whole table, read from those artefacts, must equal ``tests/golden/faces.json``:
a contract change is a diff a reviewer sees. Rewrite the file only with ``AD_WRITE_GOLDEN=1``,
and say why in the commit. Steps 2 to 4 guard the three generators; the golden file and
``tests/test_face_behaviour.py`` catch a real change of contract.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic_core import PydanticUndefined, to_jsonable_python

from agents_debate.errors import CODES
from agents_debate.faces.cli import build_parser
from agents_debate.faces.http import STREAMS, TRANSPORT, create_app
from agents_debate.faces.mcp import UNTRUSTED, UNTRUSTED_TOOLS, build_server
from agents_debate.i18n import catalogue
from agents_debate.identity import Platform
from agents_debate.service.registry import BY_ID, CAPS, FACES, REASONS, Cap
from tests.tier2 import requires_tier2

GOLDEN = Path(__file__).parent / "golden" / "faces.json"
WEB_API = Path(__file__).parent.parent / "web" / "src" / "api"
#: Wrappers exported under web/src/api that are no capability: name -> its transport route.
TRANSPORT_WRAPPERS = {"service_meta": ("GET", "/ad/v1/meta")}
#: The keys of AM's error envelope, which a documented error adds nothing to.
ENVELOPE = {"code", "message", "message_zh", "request_id", "details"}
#: A second wrapper of one capability, where a page needs two forms of its body: name -> operationId.
SAME_OPERATION = {"seats_release": "seats_assign"}
#: Where a wrapper starts, and its call: ``call<...>('<METHOD>', ...``.
EXPORTED = re.compile(r"export const (\w+) =")
CALL = re.compile(r"\bcall<[^\n]*?\(\s*'([A-Z]+)'")
#: CLI leaves that are not capabilities: the operator commands (design 20 section 5).
OPERATOR = {
    ("serve",), ("runner",), ("provision",), ("migrate",), ("mcp", "serve"),
    ("import-archive",), ("bridge",),
}  # fmt: skip
COMPOSITIONS = {
    ("run",),
    ("seat",),
    ("debates", "watch"),
    ("debates", "export"),
}  # client-side chains of capabilities (section 5.1)
NOT_A_FLAG = {"password"}  # read from the terminal or stdin, never a flag (ruling F1)
SHORTHANDS = {"judge", "rounds", "no_web_search"}  # fold into seats and config (section 5.1)
CLI_ONLY_FLAGS = {
    "result.get": {"format"},  # design 20 section 5.1: output format on the CLI face only
}
#: Codes agents_memory also has; each keeps AM's status and exit code (ruling B25).
#: ``test_shared_codes_match_agents_memory`` checks this list against AM itself in tier 2.
AM_SHARED = (
    "CONFIRMATION_REQUIRED", "CONFLICT", "INTERNAL_ERROR", "INVALID_CREDENTIALS", "NOT_FOUND",
    "OWNER_REQUIRED", "PAYLOAD_TOO_LARGE", "PINNED_KEY_NOT_ALLOWED", "RATE_LIMITED",
    "STORE_UNAVAILABLE", "TOKEN_INVALID", "UNAUTHORIZED", "VALIDATION_ERROR",
    "WORKSPACE_NOT_AVAILABLE",
)  # fmt: skip


def _no_call(*_args: Any) -> None:
    raise AssertionError("tools/list must not dispatch")


@pytest.fixture(scope="module")
def openapi() -> tuple[dict, list]:
    app = create_app(Platform("http://127.0.0.1:9"))  # nothing is called
    return app.openapi(), app.routes


@pytest.fixture(scope="module")
def tools() -> dict[str, Any]:
    async def listed() -> list:
        server = build_server(_no_call, lambda _request: "en")
        async with create_connected_server_and_client_session(server) as session:
            return (await session.list_tools()).tools

    return {tool.name: tool for tool in anyio.run(listed)}


def leaves(parser: argparse.ArgumentParser, words: tuple[str, ...] = ()) -> dict:
    """Every parser of the tree by its words; a leaf is one without subcommands."""
    found = {words: parser}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                found |= leaves(child, (*words, name))
    return found


def is_leaf(parser: argparse.ArgumentParser) -> bool:
    return not any(isinstance(a, argparse._SubParsersAction) for a in parser._actions)


def cli_arguments(parser: argparse.ArgumentParser) -> dict[str, list]:
    """dest -> [option or metavar, required]."""
    return {
        a.dest: [a.option_strings[0] if a.option_strings else a.metavar, a.required]
        for a in parser._actions
        if not isinstance(a, argparse._HelpAction)
    }


def http_arguments(doc: dict, cap: Cap) -> dict[str, list]:
    """name -> [where, required]; ``ws`` is the workspace, not a request field."""
    method, path = cap.http  # type: ignore[misc]
    op = doc["paths"][path][method.lower()]
    found = {p["name"]: [p["in"], p["required"]] for p in op.get("parameters", [])}
    body = op.get("requestBody", {}).get("content", {}).get("application/json", {})
    if body:
        schema = doc["components"]["schemas"][body["schema"]["$ref"].rsplit("/", 1)[1]]
        found |= {n: ["body", n in schema.get("required", [])] for n in schema["properties"]}
    found.pop("ws", None)
    return found


def mcp_arguments(tool: Any) -> dict[str, bool]:
    """name -> required."""
    schema = tool.inputSchema
    return {n: n in schema.get("required", []) for n in schema["properties"]}


def model_arguments(cap: Cap) -> dict[str, dict]:
    found = {}
    for name, info in cap.req.model_fields.items():
        default = info.get_default(call_default_factory=True)
        found[name] = {"required": info.is_required()}
        if default is not PydanticUndefined:
            found[name]["default"] = to_jsonable_python(default)
    return found


def table(openapi: tuple[dict, list], tools: dict[str, Any]) -> dict[str, Any]:
    """The whole contract, read from the artefacts, in the golden file's shape."""
    doc, tree = openapi[0], leaves(build_parser())
    caps = {}
    for cap in CAPS:
        row: dict[str, Any] = {
            "permission": cap.permission,
            "faces": sorted(cap.faces),
            "reasons": dict(sorted(cap.face_reason.items())),
            "arguments": model_arguments(cap),
            "destructive": cap.destructive,
            "success": cap.success,
            "emits": list(cap.emits),
        }
        if cap.http:
            op = doc["paths"][cap.http[1]][cap.http[0].lower()]
            row["http"] = [*cap.http, op["operationId"], http_arguments(doc, cap)]
        if cap.cli:
            row["cli"] = [cap.cli, cli_arguments(tree[tuple(cap.cli.split())])]
        if cap.mcp:
            tool = tools[cap.mcp]
            row["mcp"] = [cap.mcp, mcp_arguments(tool), tool.description.endswith(UNTRUSTED)]
        if cap.mcp_omit:
            row["mcp_omit"] = dict(sorted(cap.mcp_omit.items()))
        if cap.errors:
            row["errors"] = {
                code: {"status": CODES[code][0], "exit": CODES[code][1],
                       "details": model.model_json_schema()}
                for code, model in sorted(cap.errors.items())
            }  # fmt: skip
        caps[cap.id] = row
    return {
        "capabilities": caps,
        "errors": {code: list(CODES[code]) for code in sorted(CODES)},
        "am_shared": list(AM_SHARED),
        "transport": list(TRANSPORT),
        "operator_commands": sorted(" ".join(words) for words in OPERATOR),
    }


def dump(value: Any, depth: int = 0) -> str:
    """The golden file's layout: one line per field of a capability, so a diff names it."""
    if not isinstance(value, dict) or not value or depth > 2:
        return json.dumps(value, ensure_ascii=False)
    pad = " " * (depth + 1)
    rows = [f"{pad}{json.dumps(key)}: {dump(item, depth + 1)}" for key, item in value.items()]
    return "{\n" + ",\n".join(rows) + "\n" + " " * depth + "}"


def test_every_capability_has_every_face_or_a_reason_and_names_are_unique():
    missing = [
        (cap.id, face)
        for cap in CAPS
        for face in FACES
        if face not in cap.faces and cap.face_reason.get(face) not in REASONS
    ]
    assert not missing
    for attribute in ("id", "http", "cli", "mcp"):
        values = [getattr(cap, attribute) for cap in CAPS if getattr(cap, attribute)]
        assert len(values) == len(set(values)), attribute


def component(doc: dict, schema: dict) -> dict:
    """The component a ``$ref`` names."""
    named: dict = doc["components"]["schemas"][schema["$ref"].rsplit("/", 1)[1]]
    return named


def documented_details(doc: dict, answer: dict) -> str:
    """The name of the details model an operation documents for one status code: the envelope's
    (AM's five keys, nothing added) ``details``."""
    schema = answer["content"]["application/json"]["schema"]
    envelope = component(doc, schema)
    error = component(doc, envelope["properties"]["error"])
    assert set(error["properties"]) == ENVELOPE
    return str(component(doc, error["properties"]["details"])["title"])


def test_http_routes_are_the_registry_and_nothing_else(openapi):
    doc, routes = openapi
    served = set()
    for cap in CAPS:
        if not cap.http:
            continue
        method, path = cap.http
        op = doc["paths"].get(path, {}).get(method.lower())
        assert op is not None, f"{cap.id}: {method} {path} is not in the OpenAPI document"
        assert op["operationId"] == cap.id.replace(".", "_"), cap.id
        assert set(http_arguments(doc, cap)) == set(cap.req.model_fields), cap.id
        assert op.get("x-destructive", False) is cap.destructive, cap.id  # the web app asks
        for code, model in cap.errors.items():  # each declared shape is that status's answer
            status = str(CODES[code][0])
            assert documented_details(doc, op["responses"][status]) == model.__name__, cap.id
        served.add((method, path))
    documented = {(m.upper(), p) for p, ops in doc["paths"].items() for m in ops}
    assert documented == served, "an OpenAPI operation outside CAPS"
    for path, cap_id in STREAMS.items():  # a stream form: a GET beside its capability's route
        cap = BY_ID[cap_id]
        assert cap.http == ("GET", path.removesuffix("/stream")) and "web" in cap.faces, path
        served.add(("GET", path))
    for route in routes:  # the app itself, hidden routes included
        path = getattr(route, "path", "")
        if not path.startswith("/ad/v1") or path in TRANSPORT:
            continue
        for method in getattr(route, "methods", None) or {"MOUNT"}:
            if method != "HEAD":
                assert (method, path) in served, f"{method} {path} is not a capability"


def test_mcp_tools_are_the_registry_minus_its_omissions(tools):
    caps = {cap.mcp: cap for cap in CAPS if cap.mcp}
    assert set(tools) == set(caps)
    for name, tool in tools.items():
        cap = caps[name]
        want = set(cap.req.model_fields) - set(cap.mcp_omit) | {"workspace_id"}
        assert set(tool.inputSchema["properties"]) == want, name
        assert tool.description, name
    excluded = {cap.id.replace(".", "_") for cap in CAPS if not cap.mcp}
    assert not excluded & set(tools)
    # The note for text that others wrote is given by a hand-kept list of tool names (E11): each
    # name is a tool the registry serves, so a tool renamed would not lose its note in silence
    # (K:SVC-5).
    assert UNTRUSTED_TOOLS <= set(tools), UNTRUSTED_TOOLS - set(tools)
    for name in UNTRUSTED_TOOLS:
        assert tools[name].description.endswith(UNTRUSTED), name


def test_cli_leaves_are_the_registry_the_compositions_and_the_operator_commands():
    tree = leaves(build_parser())
    assert all(parser.allow_abbrev is False for parser in tree.values())
    caps = {tuple(cap.cli.split()): cap for cap in CAPS if cap.cli}
    found = {words for words, parser in tree.items() if words and is_leaf(parser)}
    assert found == set(caps) | COMPOSITIONS | OPERATOR
    for words, cap in caps.items():
        fields = set(cap.req.model_fields)
        want = fields - NOT_A_FLAG | ({"yes"} if cap.destructive else set())
        if {"seats", "config"} <= fields:
            want |= SHORTHANDS
        want |= CLI_ONLY_FLAGS.get(cap.id, set())
        assert set(cli_arguments(tree[words])) == want, cap.cli


def test_the_error_catalogue_has_both_languages_and_keeps_agents_memorys_codes():
    for code in CODES:
        for lang in ("en", "zh"):
            assert catalogue(lang).get(f"error.{code}.message"), (code, lang)
    assert set(AM_SHARED) <= set(CODES)


def _wrappers() -> dict[str, tuple[str, str]]:
    """Every wrapper under ``web/src/api``: name -> (method, file). A wrapper is an exported ``const``
    whose statement, over at most two lines, calls ``call`` with a method."""
    found: dict[str, tuple[str, str]] = {}
    for path in sorted(WEB_API.glob("*.ts")):
        if path.name == "client.ts":
            continue
        text = path.read_text(encoding="utf-8")
        starts = list(EXPORTED.finditer(text))
        for index, start in enumerate(starts):
            end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
            statement = text[start.end() : min(end, start.end() + 400)].split("\n\n")[0]
            called = CALL.search(statement)
            if called:
                name = start.group(1)
                assert name not in found, f"{name} is exported in {found.get(name)} and {path.name}"
                found[name] = (called.group(1), path.name)
    return found


def test_every_web_face_has_a_wrapper_and_every_wrapper_is_an_operation():
    """Step 7 (design 20 section 8.1): a capability that declares the web face has one exported
    wrapper under ``web/src/api``, named after its operationId and calling with its method, and a
    wrapper names an operation that exists (or is a transport route or a second form listed
    above). A wrapper's path is built by helpers this read cannot follow: the live tests call each
    page for that."""
    wrappers = _wrappers()
    wanted = {cap.id.replace(".", "_"): cap.http[0] for cap in CAPS if "web" in cap.faces}
    assert sorted(wanted.keys() - wrappers.keys()) == [], "a web face with no wrapper"
    assert sorted(set(SAME_OPERATION) - wrappers.keys()) == [], "a second form that is not there"
    named = {**wanted, **{name: wanted[cap_id] for name, cap_id in SAME_OPERATION.items()}}
    wrong = [name for name in named if wrappers[name][0] != named[name]]
    assert wrong == [], "a wrapper calls with another method than its operation"
    assert {route for _, route in TRANSPORT_WRAPPERS.values()} <= set(TRANSPORT)
    others = {name: wrappers[name][0] for name in wrappers.keys() - named.keys()}
    assert others == {
        name: method for name, (method, _) in TRANSPORT_WRAPPERS.items()
    }, "no operation"


def test_the_whole_table_equals_the_golden_file(openapi, tools, capsys):
    current = table(openapi, tools)
    if os.environ.get("AD_WRITE_GOLDEN") == "1":
        GOLDEN.write_text(dump(current) + "\n", "utf-8")
    golden = json.loads(GOLDEN.read_text("utf-8"))
    for cap_id in sorted(set(golden["capabilities"]) | set(current["capabilities"])):
        assert current["capabilities"].get(cap_id) == golden["capabilities"].get(cap_id), cap_id
    assert current == golden
    missing = sum(len(FACES - cap.faces - set(cap.face_reason)) for cap in CAPS)
    with capsys.disabled():
        print(f"\nface parity: {len(CAPS)} capabilities, {missing} missing")


@requires_tier2[0]
@requires_tier2[1]
def test_shared_codes_match_agents_memory():
    """The cross-repo half of step 6: AM's own catalogue, read by AM's own interpreter."""
    from tests.service.support import am_root

    root = am_root()
    done = subprocess.run(
        [str(root / ".venv/bin/python"), "-c",
         "import json; from agents_memory.memory.error_catalog import CATALOG;"
         " print(json.dumps({c: [r['http'], r['exit']] for c, r in CATALOG.items()}))"],
        cwd=root, capture_output=True, text=True, timeout=60,
        env={"PATH": os.environ["PATH"], "HOME": os.environ["HOME"]},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-500:]
    am = json.loads(done.stdout)
    assert sorted(set(am) & set(CODES)) == sorted(AM_SHARED)
    for code in AM_SHARED:
        assert am[code] == list(CODES[code]), code
