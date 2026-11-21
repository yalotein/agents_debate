"""agents_memory Integration

Bridges the debate runtime to the agents_memory platform
(https://github.com/yalotein/agents_memory). Debate arguments, citations and
summaries are persisted through agents_memory's official ``MemoryRepo`` API,
which stores them as an append-only event log with projections
(findings / claim provenance / sources) instead of raw SQL against a
hand-rolled schema.

The integration is OPTIONAL and degrades gracefully: if the agents_memory
package or its dependencies are not installed, or the database is unreachable,
``MemoryClient.enabled`` is ``False`` and every method becomes a no-op. The
debate runs exactly as before, just without persistent memory.

Configuration (one of):
  - ``config.memory`` in DebateConfig (enabled=True, dsn=...)
  - Environment variables: ``AGENTS_MEMORY_DSN`` + ``AGENTS_MEMORY_API_KEY``

Usage:
    client = create_memory_client(config.model_dump())
    if client and client.enabled:
        inv_id = client.start_investigation("Should we adopt remote work?")
        client.record_finding(claim="...", agent_name="Alice", stance="support")
"""

import logging
import os
import uuid
from typing import Any, Dict, List, Literal, Optional

from pydantic import SecretStr

from agents_debate.utils.display import print_warning
from agents_debate.utils.diagnostics import log_failure

logger = logging.getLogger(__name__)

# agents_memory maps agent stances onto a fixed triad; debate stances are
# support/oppose/neutral, so they need translation before persisting.
_STANCE_MAP = {
    "support": "support",
    "oppose": "contradict",
    "neutral": "uncertain",
    # MemoryRepo-native values pass through unchanged.
    "contradict": "contradict",
    "uncertain": "uncertain",
}

# Statuses accepted by MemoryRepo.record_finding.
_FINDING_STATUS_MAP = {
    "claimed": "open",
    "verified": "decided",
    "disputed": "open",
    "ruled_out": "ruled_out",
}
_MAX_CROSS_INVESTIGATIONS = 20
_MAX_FAILURES_IN_ROW = 3
# SQLSTATEs for a database without the agents_memory schema or its functions.
_SCHEMA_MISSING = {"3F000", "42P01", "42883"}
# agents_memory's heuristic recall fills empty axes with these sentences and
# tags unsupported findings; neither is a claim a debater should cite.
_RECALL_PLACEHOLDERS = {
    "Nothing settled yet.",
    "No open priorities right now.",
    "No evidence gaps — every open finding has supporting provenance.",
}
_NO_PROVENANCE_SUFFIX = " (no provenance recorded yet)"


def _real_rows(rows: Any) -> List[Any]:
    """Recall rows without agents_memory's placeholder rows."""
    return [
        row
        for row in rows or []
        if not (
            isinstance(row, str)
            and (row in _RECALL_PLACEHOLDERS or row.endswith(_NO_PROVENANCE_SUFFIX))
        )
    ]


def _refusal_step(exc: Exception) -> str:
    """Name the step that failed, never the exception text (it can hold the DSN)."""
    if getattr(exc, "code", None) == "NOT_FOUND":  # agents_memory's RLS gate refused the scope
        return (
            "scope refused (tenant must equal user, or be a team_ tenant the user belongs to; "
            "see docs/agents_memory_integration.md)"
        )
    if getattr(getattr(exc, "orig", None), "sqlstate", None) in _SCHEMA_MISSING:
        return "schema missing (run the agents_memory migrations on this database)"
    return "connect failed"


def _psycopg3_dsn(dsn: str) -> str:
    """Select the agents_memory-supported PostgreSQL driver explicitly.

    SQLAlchemy 2.0 resolves a bare ``postgresql://`` URL to psycopg2, while
    agents_memory declares psycopg 3. Do not let the resolved SQLAlchemy
    version or an accidentally installed second driver choose the DBAPI.
    """
    if dsn.startswith("postgresql://"):
        return "postgresql+psycopg://" + dsn[len("postgresql://") :]
    if dsn.startswith("postgres://"):
        return "postgresql+psycopg://" + dsn[len("postgres://") :]
    return dsn


class MemoryClient:
    """agents_memory client wrapping the official ``MemoryRepo`` API.

    The public surface mirrors the original integration so the orchestrator
    and agent nodes keep working unchanged:

    - ``enabled`` — False when agents_memory is absent/unreachable
    - ``start_investigation(topic) -> Optional[str]``
    - ``record_finding(claim, agent_name, stance, ...) -> bool``
    - ``get_debate_memory_summary() -> str``

    Everything else is best-effort: failures log a warning and return
    ``None``/``False``/``[]`` instead of raising, so a memory outage can never
    break a running debate.
    """

    def __init__(
        self,
        dsn: Optional[str] = None,
        api_key: Optional[str] = None,
        tenant: str = "agents_debate",
        user: Optional[str] = None,
        semantic_index_enabled: bool = True,
    ):
        """Initialize client.

        Args:
            dsn: Postgres DSN for the am_app role. Falls back to
                ``AGENTS_MEMORY_DSN`` env var.
            api_key: Reserved for the MCP/HTTP API path; unused by the direct
                DSN path. Falls back to ``AGENTS_MEMORY_API_KEY``.
            tenant: agents_memory tenant scope for all writes.
            user: agents_memory user scope; defaults to ``tenant`` (a personal
                workspace is the one scope agents_memory accepts without a team).
        """
        self.dsn = dsn or os.getenv("AGENTS_MEMORY_DSN")
        self.api_key = api_key or os.getenv("AGENTS_MEMORY_API_KEY")
        self.tenant = tenant
        self.user = user or tenant
        self.semantic_index_enabled = bool(semantic_index_enabled)
        self.investigation_id: Optional[str] = None
        self._topic: Optional[str] = None
        self._repo = None
        # Last summary served to an agent; the GUI result page shows it so
        # users can see what memory recall actually injected.
        self.last_memory_summary: str = ""
        self._semantic_scope_warning_shown = False
        self.failures = 0  # failed memory calls this debate; any makes ``status`` partial
        self._failures_in_row = 0
        self.enabled = bool(self.dsn)

        if self.dsn:
            try:
                self._repo = self._create_repo(self.dsn)
            except ImportError:
                # The README used to promise "one env var to enable": make the
                # missing-prerequisite case loud instead of a silent no-op.
                print_warning(
                    "AGENTS_MEMORY_DSN is set but import failed (agents_memory, "
                    "SQLAlchemy or psycopg is missing) — memory is DISABLED. Install the sibling "
                    "package alongside agents_debate (see "
                    "docs/agents_memory_integration.md)."
                )
                self._repo = None
                self.enabled = False
            except Exception:
                # Invalid DSNs and adapter construction errors must disable
                # optional memory, not abort debate setup. Do not echo the
                # exception: SQLAlchemy may include credential-bearing URLs.
                print_warning("Failed to initialize agents_memory; exception details omitted")
                log_failure(logger, "Failed to initialize agents_memory")
                self._repo = None
                self.enabled = False
            try:
                if self._repo is not None:
                    # Fail-fast reachability check so `enabled` reflects reality
                    # (SQLAlchemy engines connect lazily, which would otherwise
                    # defer the error to the first write mid-debate).
                    self._repo.list_investigations(self._make_scope())
            except Exception as exc:
                print_warning(
                    f"agents_memory {_refusal_step(exc)} — memory is DISABLED; "
                    "exception details omitted"
                )
                log_failure(logger, "agents_memory startup probe failed")
                self._repo = None
                self.enabled = False

    @staticmethod
    def _memory_api():
        """Load the public repository types from either supported import root."""
        try:
            from extensions.memory.repo import MemoryRepo, Scope
        except ImportError:
            try:
                from agents_memory.extensions.memory.repo import MemoryRepo, Scope
            except ImportError as e:
                raise ImportError(
                    "agents_memory is not importable. Install it alongside "
                    "agents_debate (pip install -e /path/to/agents_memory) "
                    "or add its repo root to PYTHONPATH. Missing: " + str(e)
                ) from e
        return MemoryRepo, Scope

    @classmethod
    def _create_repo(cls, dsn: str):
        """Build a MemoryRepo, importing agents_memory lazily.

        The import is deferred so the debate works without agents_memory
        installed (soft dependency). ``psycopg`` is SQLAlchemy's driver for
        the DSN, so it must be present too.
        """
        MemoryRepo, _Scope = cls._memory_api()
        return MemoryRepo.from_url(_psycopg3_dsn(dsn))

    # ------------------------------------------------------------------
    # Investigation lifecycle
    # ------------------------------------------------------------------

    def start_investigation(self, topic: str) -> Optional[str]:
        """Start a new investigation (one per debate).

        Args:
            topic: Debate topic (becomes the investigation title).

        Returns:
            Investigation ID (UUID string), or None when disabled/failed.
        """
        if not self.enabled or self._repo is None:
            return None

        try:
            scope = self._make_scope()
            result = self._repo.start_investigation(
                scope,
                title=f"Debate: {topic}",
                idempotency_key=f"start:{scope.thread_id}",
            )
            self.investigation_id = result["investigation_id"]
            self._topic = topic
            self._failures_in_row = 0
            return self.investigation_id
        except Exception:
            print_warning("Failed to start investigation; exception details omitted")
            log_failure(logger, "Failed to start investigation")
            self._disable_after_failure()
            return None

    def record_finding(
        self,
        claim: str,
        agent_name: str,
        stance: str = "neutral",
        evidence: Optional[str] = None,
        status: str = "claimed",
    ) -> bool:
        """Record an argument made during the debate.

        Stored as an agents_memory finding; the speaking agent and its stance
        are preserved in the structured ``detail`` payload.

        Args:
            claim: Argument content (truncated to keep events compact).
            agent_name: Speaking agent.
            stance: support / oppose / neutral (mapped to agents_memory's
                support / contradict / uncertain).
            evidence: Optional supporting evidence text.
            status: claimed / verified / disputed / ruled_out.

        Returns:
            Whether recording was successful.
        """
        if not self.enabled:
            return False
        return self._write_finding(claim, agent_name, stance, evidence, status)

    def _write_finding(
        self, claim: str, agent_name: str, stance: str, evidence: Optional[str], status: str
    ) -> bool:
        summary = (claim or "").strip()
        if self._repo is None or not summary:
            return False
        summary = summary[:500]

        detail: Dict[str, Any] = {"agent": agent_name, "stance": stance}
        if evidence:
            detail["evidence"] = evidence

        try:
            self._repo.record_finding(
                self._require_scope(),
                summary=summary,
                detail=detail,
                status=_FINDING_STATUS_MAP.get(status, "open"),
                idempotency_key=f"finding:{uuid.uuid4()}",
            )
            self._failures_in_row = 0
            return True
        except Exception:
            print_warning("Failed to record finding; exception details omitted")
            log_failure(logger, "Failed to record finding")
            self._disable_after_failure()
            return False

    def record_claim_provenance(
        self, claim: str, source: str, source_type: str = "agent_argument", confidence: float = 1.0
    ) -> bool:
        """Record the provenance (source) of a claim.

        Args:
            claim: The claim text. Must match a claim previously recorded via
                ``record_finding`` to be linked in the debate view.
            source: Source description (URL, document, or agent argument).
            source_type: Kept in the locator payload for context.
            confidence: Confidence level (0-1).

        Returns:
            Whether recording was successful.
        """
        if not self.enabled or self._repo is None:
            return False

        try:
            self._repo.record_claim_provenance(
                self._require_scope(),
                claim=claim,
                source_ref=source,
                locator={"source_type": source_type},
                stance=_STANCE_MAP.get("neutral", "uncertain"),
                confidence=confidence,
            )
            self._failures_in_row = 0
            return True
        except Exception:
            print_warning("Failed to record provenance; exception details omitted")
            log_failure(logger, "Failed to record provenance")
            self._disable_after_failure()
            return False

    def recall_investigation(self, investigation_id: Optional[str] = None) -> Dict[str, Any]:
        """Recall a previous investigation (debate) as a structured summary.

        Args:
            investigation_id: ID returned by ``start_investigation``.
                Defaults to the current debate's investigation.

        Returns:
            Dict with what_matters_now / decided / still_open / why axes,
            or ``{"error": ...}`` when disabled or not found.
        """
        if not self.enabled or self._repo is None:
            return {}

        inv_id = investigation_id or self.investigation_id
        if not inv_id:
            return {"error": "No investigation started"}

        try:
            scope = self._scope_for(inv_id)
            recall = self._repo.recall(scope, use_llm=False)
            return {
                "investigation_id": scope.investigation_id,
                "what_matters_now": _real_rows(recall.what_matters_now),
                "decided": _real_rows(recall.decided),
                "findings": _real_rows(recall.still_open),
                "why": recall.why,
            }
        except Exception:
            print_warning("Failed to recall investigation; exception details omitted")
            log_failure(logger, "Failed to recall investigation")
            self._disable_after_failure()
            return {"error": "Memory recall unavailable"}

    def get_debate_summary(self) -> Dict[str, Any]:
        """Alias of ``recall_investigation()`` for the current debate."""
        return self.recall_investigation()

    def close_investigation(self, conclusion: Optional[str] = None, decided: bool = True) -> bool:
        """Close the current investigation by recording the conclusion.

        The write is tried once even when earlier failures turned memory off.

        Args:
            conclusion: Final conclusion text of the debate.
            decided: False stores it as an open claim (the no-synthesis template).

        Returns:
            Whether recording was successful.
        """
        if self._repo is None or not self.investigation_id:
            return False
        if not conclusion:
            return True
        status = "verified" if decided else "claimed"
        return self._write_finding(conclusion, "Moderator", "neutral", None, status)

    def record_citation(
        self,
        claim: str,
        agent_name: str,
        citation_source: str,
        citation_type: Literal["url", "document", "data", "expert"],
        citation_details: Dict[str, Any],
        confidence: float = 1.0,
    ) -> bool:
        """Record a claim with structured citation for fact-checking.

        Maps onto ``MemoryRepo.record_claim_provenance``: the citation source
        becomes the provenance ``source_ref`` and the typed details go into
        the ``locator`` payload.

        Args:
            claim: Argument content.
            agent_name: Proposer (kept in locator metadata).
            citation_source: Source description (URL, document name, etc.).
            citation_type: Type of citation (url, document, data, expert).
            citation_details: Additional details stored in the locator.
            confidence: Confidence level (0-1).

        Returns:
            Whether recording was successful.
        """
        if not self.enabled or self._repo is None:
            return False

        try:
            locator = {
                "source_type": citation_type,
                "agent": agent_name,
                "details": citation_details,
            }
            self._repo.record_claim_provenance(
                self._require_scope(),
                claim=claim,
                source_ref=citation_source,
                locator=locator,
                stance=_STANCE_MAP.get("neutral", "uncertain"),
                confidence=confidence,
            )
            self._failures_in_row = 0
            return True
        except Exception:
            print_warning("Failed to record citation; exception details omitted")
            log_failure(logger, "Failed to record citation")
            self._disable_after_failure()
            return False

    def get_relevant_claims(self, topic: str, max_claims: int = 10) -> List[Dict[str, Any]]:
        """Retrieve relevant claims for a topic.

        Uses agents_memory's semantic index when reachable; otherwise scans a
        bounded prefix of investigations returned in the configured scope.

        Args:
            topic: Topic to search for.
            max_claims: Maximum number of claims to return.

        Returns:
            List of claim dicts (claim / source / stance / created_at).
        """
        if not self.enabled or self._repo is None:
            return []

        claims: List[Dict[str, Any]] = []

        # 1) Semantic search over the derived RAGFlow index (best-effort).
        try:
            result = (
                self._repo.search_index(self.tenant, topic, top_k=max_claims)
                if self.semantic_index_enabled
                else {"results": [], "degraded": True}
            )
            index_results = result.get("results")
            if not result.get("degraded") and isinstance(index_results, list) and index_results:
                claims = [
                    {
                        "claim": r.get("content") or r.get("text") or "",
                        "source": r.get("source_ref") or "agents_memory",
                        "stance": r.get("stance"),
                        "created_at": r.get("created_at"),
                        "score": r.get("score"),
                    }
                    for r in index_results
                    if isinstance(r, dict) and (r.get("content") or r.get("text"))
                    # metadata.thread_id is the hit's investigation: never
                    # recall the running debate as a "prior debate".
                    and not (
                        self.investigation_id
                        and (r.get("metadata") or {}).get("thread_id") == self.investigation_id
                    )
                ]
                if claims and not self._semantic_scope_warning_shown:
                    print_warning(
                        "agents_memory semantic-index recall is tenant-scoped and may be "
                        "shared with other users in the same tenant. Do not use this "
                        "index where same-tenant user isolation is required."
                    )
                    self._semantic_scope_warning_shown = True
        except Exception:
            pass

        # 2) Fallback: summaries from the first listed investigations. The default
        # MemoryRepo.from_url() has no semantic index, so an index-only
        # fallback would make cross-debate recall silently impossible.
        if not claims:
            try:
                investigations = self._repo.list_investigations(
                    self._make_scope(), namespace="investigation"
                )
            except Exception:
                print_warning(
                    "Failed to list agents_memory investigations; exception details omitted"
                )
                log_failure(logger, "Failed to list agents_memory investigations")
                self._disable_after_failure()
                investigations = []

            for investigation in investigations[:_MAX_CROSS_INVESTIGATIONS]:
                investigation_id = investigation.get("id")
                if not investigation_id or investigation_id == self.investigation_id:
                    continue  # the running debate is not its own "prior debate"
                try:
                    recalled = self._repo.recall(self._scope_for(investigation_id), use_llm=False)
                except Exception:
                    print_warning(
                        "Failed to recall agents_memory investigation; exception details omitted"
                    )
                    log_failure(logger, "Failed to recall agents_memory investigation")
                    self._disable_after_failure()
                    break

                source = investigation.get("title") or "agents_memory investigation"
                for axis in ("what_matters_now", "decided", "still_open"):
                    for row in _real_rows(getattr(recalled, axis, None)):
                        text = (
                            row
                            if isinstance(row, str)
                            else (
                                row.get("summary") or row.get("claim") or ""
                                if isinstance(row, dict)
                                else ""
                            )
                        )
                        if not text:
                            continue
                        claims.append(
                            {
                                "claim": text,
                                "source": source,
                                "stance": None,
                                "created_at": investigation.get("last_activity"),
                                "score": None,
                            }
                        )
                        if len(claims) >= max_claims:
                            return claims[:max_claims]

        return claims[:max_claims]

    def get_debate_memory_summary(self, topic: Optional[str] = None) -> str:
        """Get formatted summary of debate memory for agent context.

        Injected into AI-controlled agent prompts so they can reference earlier
        arguments and provenance. With ``topic``, the summary is widened to
        cross-investigation recall: the tenant-wide semantic index spans every
        investigation, so findings recorded by EARLIER debates reach this one
        (plan M5.1).

        Args:
            topic: Debate topic; enables cross-investigation search when given.

        Returns:
            Formatted string of relevant claims, or "" when nothing recorded.
        """
        if not self.enabled or self._repo is None:
            return ""

        parts: List[str] = []
        idx = 1
        recalled = self.recall_investigation()
        if not recalled.get("error") and any(
            recalled.get(k) for k in ("what_matters_now", "decided", "findings")
        ):
            parts.append("=== Relevant Claims from Discussion ===")
            for text in recalled.get("what_matters_now") or []:
                parts.append(f"\n{idx}. {text}")
                idx += 1
            for text in recalled.get("decided") or []:
                parts.append(f"\n{idx}. [Settled] {text}")
                idx += 1
            for row in recalled.get("why") or []:
                if isinstance(row, dict) and row.get("claim"):
                    src = row.get("source_ref") or "agent argument"
                    parts.append(f"   - Evidence: {row['claim']} ({src})")

        if topic:
            already = "\n".join(parts)
            cross: List[str] = []
            for claim in self.get_relevant_claims(topic):
                text = (claim.get("claim") or "").strip()
                if not text or text in already:
                    continue
                src = claim.get("source") or "agents_memory"
                cross.append(f"\n{idx}. [Prior debate] {text} ({src})")
                idx += 1
            if cross:
                parts.append("=== Findings from Earlier Investigations ===")
                parts.extend(cross)

        summary = "\n".join(parts)
        self.last_memory_summary = summary
        return summary

    def close(self):
        """Release the database engine."""
        if self._repo is not None:
            try:
                self._repo.dispose()
            except Exception:
                pass
            self._repo = None
            self.enabled = False

    @property
    def status(self) -> str:
        """``ok``, ``partial`` (some memory calls failed) or ``off``; reported in the run result."""
        if self.failures:
            return "partial"
        return "ok" if self.enabled else "off"

    def _disable_after_failure(self) -> None:
        """Count a failure; stop retrying only after three in a row."""
        self.failures += 1
        self._failures_in_row += 1
        if self._failures_in_row >= _MAX_FAILURES_IN_ROW:
            self.enabled = False

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _make_scope(self):
        """Create a fresh investigation Scope (new UUID per debate)."""
        _, Scope = self._memory_api()

        return Scope(
            tenant=self.tenant,
            user_id=self.user,
            namespace="investigation",
            thread_id=str(uuid.uuid4()),
        )

    def _scope_for(self, investigation_id: str):
        """Rebuild the Scope for a known investigation id."""
        _, Scope = self._memory_api()

        return Scope(
            tenant=self.tenant,
            user_id=self.user,
            namespace="investigation",
            thread_id=investigation_id,
        )

    def _require_scope(self):
        """Scope of the active investigation; starts one lazily if needed."""
        if not self.investigation_id:
            if not self.start_investigation(self._topic or "Untitled debate"):
                raise RuntimeError("agents_memory investigation not started")
        return self._scope_for(self.investigation_id)


def _plain(value: Any) -> Optional[str]:
    """Unwrap a pydantic SecretStr from a DebateConfig dump; plain strings pass."""
    if isinstance(value, SecretStr):
        return value.get_secret_value()
    return None if value is None else str(value)


def create_memory_client(config: Dict[str, Any]) -> Optional[MemoryClient]:
    """Create memory client from a DebateConfig dump.

    ``memory.enabled=None`` is automatic: an environment DSN enables memory,
    while no DSN leaves it off. ``enabled=False`` is an explicit opt-out even
    when an environment DSN exists. ``enabled=True`` requires a DSN from config
    or environment. A config DSN overrides the environment DSN.

    Args:
        config: DebateConfig.model_dump() dict, may be partial.

    Returns:
        MemoryClient instance, or None when memory is not enabled.
    """
    memory_config = (config or {}).get("memory") or {}
    env_dsn = os.getenv("AGENTS_MEMORY_DSN")
    enabled = memory_config.get("enabled")
    dsn = _plain(memory_config.get("dsn")) or env_dsn

    if enabled is False:
        # An explicit opt-out takes precedence over a process environment DSN.
        return None

    if enabled is not True and not env_dsn:
        # Automatic mode without an env DSN stays off; config DSN alone is not
        # an implicit opt-in.
        return None

    if not dsn:
        # Enabled but no DSN anywhere: cannot connect.
        if enabled is True:
            print_warning("Shared memory was enabled but no DSN is configured; memory is disabled")
        return None

    return MemoryClient(
        dsn=dsn,
        api_key=_plain(memory_config.get("api_key")),
        tenant=memory_config.get("tenant", "agents_debate"),
        user=memory_config.get("user"),
        semantic_index_enabled=memory_config.get("semantic_index_enabled", True),
    )
