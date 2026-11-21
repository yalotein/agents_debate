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
from typing import Literal, get_args

from pydantic import BaseModel

from . import debates, doctor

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
NOT_MCP = FACES - {"mcp"}
D = "/ad/v1/w/{ws}/debates"

CAPS: tuple[Cap, ...] = (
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
        emits=("debate.created",),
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

BY_ID: Mapping[str, Cap] = MappingProxyType({cap.id: cap for cap in CAPS})
