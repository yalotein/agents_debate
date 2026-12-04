"""Chat bridges: who in a chat may speak through a bridge, as whom (design 12 section 7, D2).

A workspace owner binds one chat sender (a Feishu ``open_id``) to one agents_memory account of
the workspace, for one bridge account. The bridge calls the API with its own key and names the
sender in the ``X-AD-Sender: feishu:<open_id>`` header; ``act_for`` then runs the call as the
bound account, so the host check, the live membership check of the gate and the name on an
intervention are that person's. Without a binding for this bridge the call is refused with
``SENDER_NOT_BOUND``. Only an intervention, pause, resume and stop may be sent for someone.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from ..errors import ApiError
from .agents import _audit
from .context import Ctx
from .debates import Strict, Text

#: What a bridge may do for a bound sender.
VIA = frozenset({"interventions.post", "debates.pause", "debates.resume", "debates.stop"})
CHANNELS = ("feishu",)
EXTERNAL = r"^[A-Za-z0-9_-]{1,128}$"
COLUMNS = "channel, external_id, user_id, bridge_user_id, display_name, created_by, created_at"


class BindingRef(Strict):
    external_id: str = Field(pattern=EXTERNAL)


class BindRequest(BindingRef):
    user_id: str = Field(min_length=1, max_length=256)  # the account the sender speaks as
    bridge_user_id: str = Field(min_length=1, max_length=256)  # the bridge's own account
    name: Text | None = Field(None, min_length=1, max_length=80)  # shown on interventions


class Binding(BaseModel):
    channel: str
    external_id: str
    user_id: str
    bridge_user_id: str
    display_name: str
    created_by: str
    created_at: datetime


class Bindings(BaseModel):
    items: list[Binding]


def _owner(ctx: Ctx) -> None:
    if ctx.role != "owner":
        raise ApiError("OWNER_REQUIRED")


def bind(ctx: Ctx, req: BindRequest) -> Binding:
    """Create or replace the binding of one Feishu sender (owner only, audited)."""
    _owner(ctx)
    row = ctx.conn.execute(
        "INSERT INTO agents_debate.bridge_bindings (tenant, channel, external_id, user_id,"
        " bridge_user_id, display_name, created_by) VALUES (%s, 'feishu', %s, %s, %s, %s, %s)"
        " ON CONFLICT (tenant, channel, external_id) DO UPDATE SET user_id = excluded.user_id,"
        " bridge_user_id = excluded.bridge_user_id, display_name = excluded.display_name,"
        f" created_by = excluded.created_by, created_at = now() RETURNING {COLUMNS}",
        (ctx.workspace, req.external_id, req.user_id, req.bridge_user_id,
         req.name or req.user_id, ctx.user_id),
    ).fetchone()  # fmt: skip
    _audit(ctx, "bridge.bound", f"feishu:{req.external_id}", user_id=req.user_id,
           bridge_user_id=req.bridge_user_id)  # fmt: skip
    return Binding(**dict(zip(COLUMNS.split(", "), row)))


def unbind(ctx: Ctx, req: BindingRef) -> None:
    _owner(ctx)
    done = ctx.conn.execute(
        "DELETE FROM agents_debate.bridge_bindings WHERE channel = 'feishu' AND external_id = %s",
        (req.external_id,),
    ).rowcount
    if not done:
        raise ApiError("NOT_FOUND", {"object": "binding"})
    _audit(ctx, "bridge.unbound", f"feishu:{req.external_id}")


def list_bindings(ctx: Ctx, req: Strict) -> Bindings:
    _owner(ctx)
    rows = ctx.conn.execute(
        f"SELECT {COLUMNS} FROM agents_debate.bridge_bindings ORDER BY channel, external_id"
    ).fetchall()
    return Bindings(items=[Binding(**dict(zip(COLUMNS.split(", "), row))) for row in rows])


def act_for(cap_id: str, ctx: Ctx, sender: str) -> None:
    """The caller is a bridge speaking for ``sender`` (``feishu:<open_id>``): from here on the
    call is the bound account's, named as the owner named it. The caller must be the bridge
    account the binding names, so no other member can speak for anyone."""
    from .. import db
    from ..identity import Principal

    channel, _, external = sender.partition(":")
    if cap_id not in VIA or channel not in CHANNELS or not external or len(external) > 128:
        field = {"field": "X-AD-Sender", "reason": "not_allowed"}
        raise ApiError("VALIDATION_ERROR", {"fields": [field]})
    assert ctx.workspace is not None
    with db.tenant(ctx.workspace, ctx.user_id) as (conn, _role):  # the bridge is a member
        row = conn.execute(
            "SELECT user_id, display_name FROM agents_debate.bridge_bindings"
            " WHERE channel = %s AND external_id = %s AND bridge_user_id = %s",
            (channel, external, ctx.user_id),
        ).fetchone()
    if row is None:
        raise ApiError("SENDER_NOT_BOUND")
    # shortcut: the rate limits already counted the bridge's own key, so a whole chat shares
    # one credential's rates (interventions 10 a minute); count per sender if a group hits it.
    ctx.bridge = ctx.user_id  # every event of the call names the bridge too (_append_event)
    ctx.principal = Principal(row[0], None, "bridge", None, None, None)
    ctx.sender, ctx.channel = row[1], channel
