"""``result.get``: the stored result of an ended debate (design 11 section 8, Wave 5 part).

The runner writes it once, with the run's end (``results``, PK ``debate_id``). Wave 7 grows the
document to ``debate-result/1`` with the claim ledger; until then it holds the status, the
reason and the judge's ``synthesis``, and ``markdown`` is the judge's text.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from ..errors import ApiError
from .context import Ctx
from .debates import DebateRef


class Result(BaseModel):
    debate_id: UUID
    status: str
    status_reason: str | None
    synthesis: dict[str, Any] | None
    markdown: str
    created_at: datetime


def get(ctx: Ctx, req: DebateRef) -> Result:
    row = ctx.conn.execute(
        "SELECT document, markdown, created_at FROM agents_debate.results WHERE debate_id = %s",
        (req.debate_id,),
    ).fetchone()
    if row is None:
        raise ApiError("RESULT_NOT_READY")
    document, markdown, created_at = row
    return Result(
        debate_id=req.debate_id, status=document.get("status", ""),
        status_reason=document.get("status_reason"), synthesis=document.get("synthesis"),
        markdown=markdown, created_at=created_at,
    )  # fmt: skip
