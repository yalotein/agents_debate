"""``CAPS``: the only list of capabilities in the product (design 20 section 3).

The HTTP routes (``faces/http.py``), the CLI tree (``faces/cli.py``) and the MCP tools
(``faces/mcp.py``) are built from this list by three loops. A face that is missing needs a
reason from the fixed list of three; ``Cap.__post_init__`` refuses anything else at import.
Every request also takes the workspace, which each face supplies its own way (HTTP path
``{ws}``, CLI ``--workspace``, MCP ``workspace_id``); it is not a ``req`` field.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal, get_args

from pydantic import BaseModel

from . import agents, bridges, control, debates, doctor, events, interventions, ledger
from . import publish, results, turns
from . import identity as idn

Face = Literal["http", "cli", "mcp", "web"]
FaceReason = Literal["secret_in_or_out", "administration", "browser_transport"]
Permission = Literal["public", "signed_in", "member", "participant", "host", "owner", "seat_holder"]
FACES: frozenset[Face] = frozenset(get_args(Face))
REASONS = frozenset(get_args(FaceReason))


@dataclass(frozen=True)
class Cap:
    id: str  # "debates.pause"
    fn: Callable[..., BaseModel | None]  # the only place the work and the permission check happen
    req: type[BaseModel]  # request fields; every face takes exactly these
    res: type[BaseModel] | None  # None: no body (HTTP 204)
    permission: Permission
    http: tuple[str, str] | None  # ("POST", "/ad/v1/w/{ws}/debates/{debate_id}/pause")
    cli: str | None  # "debates pause"
    mcp: str | None  # "debate_pause"
    faces: frozenset[Face]
    face_reason: Mapping[Face, FaceReason] = MappingProxyType({})  # one entry per missing face
    mcp_omit: Mapping[str, FaceReason] = MappingProxyType({})  # request fields MCP does not offer
    emits: tuple[str, ...] = ()  # event types this capability may write
    destructive: bool = False  # the CLI asks or needs --yes; the web app shows a confirm step
    success: int = 200

    def __post_init__(self) -> None:
        for face in FACES:
            present, reason = face in self.faces, self.face_reason.get(face)
            if present and reason is not None:
                raise ValueError(f"{self.id}: a reason for face {face}, which exists")
            if not present and reason not in REASONS:
                raise ValueError(f"{self.id}: face {face} is missing without a reason")
        for face, value in (("http", self.http), ("cli", self.cli), ("mcp", self.mcp)):
            if (value is not None) != (face in self.faces):
                raise ValueError(f"{self.id}: {face} is set only when the face exists")
        if "web" in self.faces and "http" not in self.faces:
            raise ValueError(f"{self.id}: the web app reaches a capability over HTTP only")
        for name, reason in self.mcp_omit.items():
            if name not in self.req.model_fields or reason not in REASONS:
                raise ValueError(f"{self.id}: mcp_omit {name} is not a request field")

    @property
    def scoped(self) -> bool:
        """The HTTP path names a workspace."""
        return self.http is not None and "{ws}" in self.http[1]


ALL: frozenset[Face] = FACES
NOT_MCP: frozenset[Face] = FACES - {"mcp"}
D = "/ad/v1/w/{ws}/debates"
V, W = "/ad/v1", "/ad/v1/w/{ws}"
A = W + "/agents"


def _person(
    id: str,
    req: type[BaseModel],
    res: type[BaseModel] | None,
    permission: Permission,
    http: tuple[str, str],
    cli: str | None,
    mcp_reason: FaceReason,
    *,
    fn: Callable[..., BaseModel | None] | None = None,
    destructive: bool = False,
    success: int = 200,
) -> Cap:
    """An identity pass-through (ruling B1): never on MCP; off the CLI only for a mailed link."""
    faces: frozenset[Face] = NOT_MCP if cli else frozenset({"http", "web"})
    reason: dict[Face, FaceReason] = {"mcp": mcp_reason}
    if not cli:
        reason["cli"] = "browser_transport"
    return Cap(
        id, fn or idn.through(id), req, res, permission, http, cli, None, faces,
        face_reason=MappingProxyType(reason), destructive=destructive, success=success,
    )  # fmt: skip


SECRET: FaceReason = "secret_in_or_out"
ADMIN: FaceReason = "administration"
LINK: FaceReason = "browser_transport"
Am, No = idn.AmBody, idn.NoFields

IDENTITY: tuple[Cap, ...] = (
    _person("auth.login", idn.Login, Am, "public", ("POST", V + "/auth/session"), "auth login",
            SECRET),
    _person("auth.logout", No, None, "signed_in", ("DELETE", V + "/auth/session"), "auth logout",
            ADMIN, fn=idn.logout, success=204),
    _person("auth.whoami", No, Am, "signed_in", ("GET", V + "/me"), "auth whoami", ADMIN,
            fn=idn.whoami),
    _person("auth.reset_request", idn.Email, Am, "public", ("POST", V + "/auth/password-reset"),
            None, LINK, success=202),
    _person("auth.magic_request", idn.Email, Am, "public", ("POST", V + "/auth/magic-link"),
            None, LINK, success=202),
    _person("auth.password_set", idn.TokenPassword, None, "public",
            ("POST", V + "/auth/password"), None, LINK, success=204),
    _person("auth.reset_confirm", idn.TokenPassword, Am, "public",
            ("POST", V + "/auth/password-reset/confirm"), None, LINK),
    _person("auth.magic_redeem", idn.Token, Am, "public", ("POST", V + "/auth/magic-link/redeem"),
            None, LINK),
    _person("workspaces.list", No, Am, "signed_in", ("GET", V + "/workspaces"), "workspaces list",
            ADMIN),
    _person("workspaces.create", idn.WorkspaceName, Am, "signed_in", ("POST", V + "/workspaces"),
            "workspaces create", ADMIN, success=201),
    _person("members.list", idn.Page, Am, "member", ("GET", W + "/members"), "members list",
            ADMIN),
    _person("members.add", idn.Account, Am, "owner", ("POST", W + "/members"), "members add",
            ADMIN, success=201),
    _person("members.remove", idn.UserRef, None, "member", ("DELETE", W + "/members/{user_id}"),
            "members remove", ADMIN, fn=idn.remove_member, destructive=True,
            success=204),  # an owner removes anyone; a member only themself (35 B3)
    _person("invites.create", idn.Account, Am, "owner", ("POST", W + "/invites"),
            "invites create", ADMIN, success=201),
    _person("invites.list", No, Am, "member", ("GET", W + "/invites"), "invites list", ADMIN),
    _person("invites.revoke", idn.InviteRef, None, "owner",
            ("DELETE", W + "/invites/{invite_id}"), "invites revoke", ADMIN, destructive=True,
            success=204),
    _person("invites.accept", idn.InviteRef, Am, "signed_in",
            ("POST", V + "/invites/{invite_id}/accept"), "invites accept", ADMIN),
    _person("keys.list", idn.Page, Am, "signed_in", ("GET", V + "/keys"), "keys list", SECRET),
    _person("keys.create", idn.KeyCreate, Am, "signed_in", ("POST", V + "/keys"), "keys create",
            SECRET, success=201),
    _person("keys.revoke", idn.KeyRef, None, "signed_in", ("DELETE", V + "/keys/{key_id}"),
            "keys revoke", SECRET, destructive=True, success=204),
)  # fmt: skip

CAPS: tuple[Cap, ...] = IDENTITY + (
    Cap(
        "debates.create",
        debates.create,
        debates.CreateRequest,
        debates.Debate,
        "member",
        ("POST", D),
        "debates create",
        "debate_create",
        ALL,
        emits=("debate.created", "memory.recalled", "debate.queued"),
        success=201,
    ),
    Cap(
        "debates.list",
        debates.list_debates,
        debates.ListRequest,
        debates.DebatePage,
        "member",
        ("GET", D),
        "debates list",
        "debate_list",
        ALL,
    ),
    Cap(
        "debates.get",
        debates.get,
        debates.DebateRef,
        debates.Debate,
        "member",
        ("GET", D + "/{debate_id}"),
        "debates show",
        "debate_get",
        ALL,
    ),
    Cap(
        "debates.update",
        debates.update,
        debates.UpdateRequest,
        debates.Debate,
        "host",
        ("PATCH", D + "/{debate_id}"),
        "debates update",
        "debate_update",
        ALL,
        emits=("debate.updated",),
    ),
    Cap(
        "debates.delete",
        debates.delete,
        debates.DebateRef,
        None,
        "host",
        ("DELETE", D + "/{debate_id}"),
        "debates delete",
        None,
        NOT_MCP,
        face_reason=MappingProxyType({"mcp": "administration"}),
        destructive=True,
        success=204,
    ),
    Cap(
        "debates.start",
        control.start,
        debates.DebateRef,
        debates.Debate,
        "host",
        ("POST", D + "/{debate_id}/start"),
        "debates start",
        "debate_start",
        ALL,
        emits=("memory.recalled", "debate.queued"),
    ),
    Cap(
        "debates.pause",
        control.pause,
        control.ControlRequest,
        debates.Debate,
        "host",
        ("POST", D + "/{debate_id}/pause"),
        "debates pause",
        "debate_pause",
        ALL,
        emits=("control.paused",),
    ),
    Cap(
        "debates.resume",
        control.resume,
        control.ControlRequest,
        debates.Debate,
        "host",
        ("POST", D + "/{debate_id}/resume"),
        "debates resume",
        "debate_resume",
        ALL,
        emits=("control.resumed",),
    ),
    Cap(
        "debates.stop",
        control.stop,
        control.ControlRequest,
        debates.Debate,
        "host",
        ("POST", D + "/{debate_id}/stop"),
        "debates stop",
        "debate_stop",
        ALL,
        emits=("control.stop_requested", "intervention.dropped", "debate.completed"),
        destructive=True,
    ),
    Cap(
        "interventions.post",
        interventions.post,
        interventions.InterventionRequest,
        interventions.Intervention,
        "participant",
        ("POST", D + "/{debate_id}/interventions"),
        "debates say",
        "debate_intervene",
        ALL,
        emits=("intervention.posted",),
        success=202,
    ),
    Cap(
        "events.list",
        events.list_events,
        events.EventsRequest,
        events.EventPage,
        "member",
        ("GET", D + "/{debate_id}/events"),
        "debates events",
        "debate_events",
        ALL,
    ),
    Cap(
        "seats.assign",
        turns.assign,
        turns.AssignRequest,
        debates.Debate,
        "participant",
        ("PUT", D + "/{debate_id}/seats/{seat_id}/assignee"),
        "seats assign",
        "debate_seat_assign",
        ALL,
        emits=("seat.assigned",),
    ),
    Cap(
        "turns.next",
        turns.next_turn,
        turns.NextRequest,
        turns.Offered,
        "seat_holder",
        ("POST", W + "/turns/next"),
        "turns next",
        "debate_turn_next",
        ALL,
        emits=("turn.claimed",),
    ),
    Cap(
        "turns.submit",
        turns.submit,
        turns.SubmitRequest,
        turns.Answered,
        "seat_holder",
        ("POST", W + "/turns/{turn_id}/speech"),
        "turns submit",
        "debate_turn_submit",
        ALL,
    ),
    Cap(
        "turns.decline",
        turns.decline,
        turns.DeclineRequest,
        turns.Answered,
        "seat_holder",
        ("POST", W + "/turns/{turn_id}/decline"),
        "turns decline",
        "debate_turn_decline",
        ALL,
    ),
    Cap(
        "agents.register",
        agents.register,
        agents.AgentRequest,
        agents.Agent,
        "member",
        ("POST", A),
        "agents register",
        "debate_agent_register",
        ALL,
        mcp_omit=MappingProxyType({"credential": SECRET}),  # B2: a remote agent's secret
        success=201,
    ),
    Cap(
        "agents.list",
        agents.list_agents,
        agents.AgentPage,
        agents.Agents,
        "member",
        ("GET", A),
        "agents list",
        "debate_agent_list",
        ALL,
    ),
    Cap(
        "agents.get",
        agents.get,
        agents.AgentRef,
        agents.Agent,
        "member",
        ("GET", A + "/{agent_id}"),
        "agents show",
        "debate_agent_get",
        ALL,
    ),
    Cap(
        "agents.check",
        agents.check,
        agents.CheckRequest,
        agents.Agent,
        "member",
        ("POST", A + "/{agent_id}/check"),
        "agents check",
        "debate_agent_check",
        ALL,
        mcp_omit=MappingProxyType({"accept_card": ADMIN}),  # trusting a changed card: a person
    ),
    Cap(
        "agents.remove",
        agents.remove,
        agents.AgentRef,
        None,
        "member",
        ("DELETE", A + "/{agent_id}"),
        "agents remove",
        None,
        NOT_MCP,
        face_reason=MappingProxyType({"mcp": ADMIN}),
        destructive=True,
        success=204,
    ),
    Cap(
        "seat_tokens.create",
        agents.token_create,
        agents.AgentRef,
        agents.NewSeatToken,
        "member",
        ("POST", A + "/{agent_id}/tokens"),
        "agents token create",
        None,
        NOT_MCP,
        face_reason=MappingProxyType({"mcp": SECRET}),
        success=201,
    ),
    Cap(
        "seat_tokens.list",
        agents.token_list,
        agents.AgentRef,
        agents.SeatTokens,
        "member",
        ("GET", A + "/{agent_id}/tokens"),
        "agents token list",
        None,
        NOT_MCP,
        face_reason=MappingProxyType({"mcp": SECRET}),
    ),
    Cap(
        "seat_tokens.revoke",
        agents.token_revoke,
        agents.TokenRef,
        None,
        "member",
        ("DELETE", A + "/{agent_id}/tokens/{token_id}"),
        "agents token revoke",
        None,
        NOT_MCP,
        face_reason=MappingProxyType({"mcp": SECRET}),
        destructive=True,
        success=204,
    ),
    Cap(
        "result.get",
        results.get,
        debates.DebateRef,
        results.Result,
        "member",
        ("GET", D + "/{debate_id}/result"),
        "result show",
        "debate_result",
        ALL,
    ),
    Cap(
        "ledger.get",
        ledger.get,
        debates.DebateRef,
        ledger.Ledger,
        "member",
        ("GET", D + "/{debate_id}/ledger"),
        "ledger show",
        "debate_ledger",
        ALL,
    ),
    Cap(
        "memory.publish",
        publish.publish,
        publish.PublishRequest,
        publish.Publication,
        "host",
        ("POST", D + "/{debate_id}/memory-publication"),
        "memory publish",
        "debate_publish_memory",
        ALL,
        emits=("memory.published",),
    ),
    Cap(
        "system.doctor",
        doctor.doctor,
        doctor.DoctorRequest,
        doctor.DoctorReport,
        "signed_in",
        ("GET", "/ad/v1/doctor"),
        "doctor",
        "debate_doctor",
        ALL,
    ),
)


def _bridge(
    id: str,
    fn: Callable[..., BaseModel | None],
    req: type[BaseModel],
    res: type[BaseModel] | None,
    method: str,
    cli: str,
    **more: Any,
) -> Cap:
    """Who in a chat speaks through a bridge, as whom: an owner's act, never an MCP tool (B2)."""
    path = W + "/bridges/feishu/bindings" + ("" if method == "GET" else "/{external_id}")
    return Cap(id, fn, req, res, "owner", (method, path), cli, None, NOT_MCP,
               face_reason=MappingProxyType({"mcp": ADMIN}), **more)  # fmt: skip


CAPS += (  # Wave 10 row 10.1 (design 12 section 7, D2)
    _bridge("bridges.bind", bridges.bind, bridges.BindRequest, bridges.Binding, "PUT",
            "bridges bind"),
    _bridge("bridges.list", bridges.list_bindings, No, bridges.Bindings, "GET", "bridges list"),
    _bridge("bridges.unbind", bridges.unbind, bridges.BindingRef, None, "DELETE",
            "bridges unbind", destructive=True, success=204),
)  # fmt: skip

BY_ID: Mapping[str, Cap] = MappingProxyType({cap.id: cap for cap in CAPS})
