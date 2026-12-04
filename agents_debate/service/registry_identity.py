"""Capability types and the 21 identity pass-through capabilities (design 20 section 3.2, B1, F59).

Split out of :mod:`agents_debate.service.registry` to stay under the 500-line house limit;
:mod:`agents_debate.service.registry` re-exports every public symbol here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, get_args

from pydantic import BaseModel

from ..errors import CODES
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
    #: A code it answers with details of a declared shape: code -> the model of ``details``
    #: (``ApiError(code, Model(...).model_dump(mode="json"))``). The HTTP face documents each
    #: as that status code's answer, the parity test keeps the shapes in the golden file. At
    #: most one per status code: an answer has one documented shape.
    errors: Mapping[str, type[BaseModel]] = MappingProxyType({})

    def __post_init__(self) -> None:
        if any(code not in CODES for code in self.errors):
            raise ValueError(f"{self.id}: errors names a code outside the catalogue")
        if len({CODES[code][0] for code in self.errors}) != len(self.errors):
            raise ValueError(f"{self.id}: two of its errors share an HTTP status code")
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
V, W = "/ad/v1", "/ad/v1/w/{ws}"
SECRET: FaceReason = "secret_in_or_out"
ADMIN: FaceReason = "administration"
LINK: FaceReason = "browser_transport"
Am, No = idn.AmBody, idn.NoFields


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
    emits: tuple[str, ...] = (),
) -> Cap:
    """An identity pass-through (ruling B1): never on MCP; off the CLI only for a mailed link."""
    faces: frozenset[Face] = NOT_MCP if cli else frozenset({"http", "web"})
    reason: dict[Face, FaceReason] = {"mcp": mcp_reason}
    if not cli:
        reason["cli"] = "browser_transport"
    return Cap(
        id, fn or idn.through(id), req, res, permission, http, cli, None, faces,
        face_reason=MappingProxyType(reason), destructive=destructive, success=success,
        emits=emits,
    )  # fmt: skip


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
            "members remove", ADMIN, fn=idn.remove_member, destructive=True, success=204,
            emits=("seat.assigned",)),  # whoever goes loses their human seats (35 B3, ADFIX-3-3)
    _person("invites.create", idn.Account, Am, "owner", ("POST", W + "/invites"),
            "invites create", ADMIN, success=201),
    _person("invites.list", No, Am, "member", ("GET", W + "/invites"), "invites list", ADMIN),
    _person("invites.mine", No, Am, "signed_in", ("GET", V + "/invites"), "invites mine", ADMIN),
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
