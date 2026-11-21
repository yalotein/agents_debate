#!/usr/bin/env python3
"""Run a rollback-isolated agents_debate ↔ agents_memory Postgres boundary probe.

Requires AGENTS_MEMORY_TEST_QA_DSN pointing to a disposable loopback database
whose name contains a delimited ``qa`` or ``test`` marker. Writes run through
MemoryRepo.bound() inside one outer transaction and are rolled back even when
an assertion fails. To run the partial-write failure branch, the database
administrator must install ``agents_memory.qa_reject_findings`` as a
BEFORE-INSERT trigger on ``agents_memory.findings`` that uses a disposable
non-transactional sequence to reject only the second finding insert for
``agents_debate_qa_fail_`` tenants; later inserts must be allowed to exercise
recovery with a fresh client.
"""

from __future__ import annotations

import os
import re
import contextlib
import io
import tempfile
import uuid
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from unittest.mock import patch

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, MemoryConfig, TerminationConfig
from agents_debate.core.message_gateway import reset_message_gateway
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.base import AgentResult
from agents_debate.utils.memory import MemoryClient


def _qa_url():
    raw = os.getenv("AGENTS_MEMORY_TEST_QA_DSN", "").strip()
    if not raw:
        raise SystemExit("Set AGENTS_MEMORY_TEST_QA_DSN to a disposable loopback QA database.")
    try:
        url = make_url(raw)
    except Exception as exc:
        raise SystemExit("AGENTS_MEMORY_TEST_QA_DSN is not a valid SQLAlchemy URL.") from exc
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Refusing non-loopback AGENTS_MEMORY_TEST_QA_DSN.")
    if not re.search(r"(?:^|[_-])(qa|test)(?:$|[_-])", url.database or "", re.IGNORECASE):
        raise SystemExit("Database name must contain a delimited 'qa' or 'test' marker.")
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    return url


def _assert(condition: Any, message: str) -> None:
    if not condition:
        raise AssertionError(message)


class _ScriptedProvider:
    """Offline provider stand-in; only the memory boundary is real."""

    def __init__(self, reply: str):
        self.reply = reply
        self.instructions: list[str] = []

    def call_agent(self, instruction: str, system_prompt: str | None = None, **_kwargs):
        self.instructions.append(instruction)
        return AgentResult(success=True, result=self.reply, trajectory=[], metadata={})

    def stop(self) -> None:
        pass


def _run_database_backed_debate(repo, *, dsn, tenant, user, topic, reply):
    reset_message_gateway()
    provider = _ScriptedProvider(reply)
    agent = ProviderAgent(
        name="QA-Agent",
        persona="A test debate participant",
        provider=provider,
        stance="support",
    )
    config = DebateConfig(
        topic=topic,
        agents=[AgentConfig(name=agent.name, stance="support", role=agent.role)],
        termination=TerminationConfig(max_rounds=1),
        memory=MemoryConfig(enabled=True, dsn=dsn, tenant=tenant, user=user),
    )
    orchestrator = DebateOrchestrator(use_provider_agent=True)
    run_log = io.StringIO()
    with patch.object(MemoryClient, "_create_repo", return_value=repo):
        with contextlib.redirect_stdout(run_log), contextlib.redirect_stderr(run_log):
            orchestrator.setup(config, prebuilt_agents={agent.name: agent})
            result = orchestrator.run_debate()
    memory_client = orchestrator.memory_client
    memory_enabled_after_run = bool(memory_client and memory_client.enabled)
    if memory_client is not None:
        memory_client.close()
    return result, provider, memory_enabled_after_run, run_log.getvalue()


def main() -> int:
    url = _qa_url()
    engine = create_engine(url, pool_pre_ping=True)
    # agents_memory 0.3 row-level security accepts a personal scope only when
    # tenant == user, so every client is one account id used as both (row 1.8).
    tenant = f"agents_debate_qa_{uuid.uuid4().hex}"
    other_user_tenant = f"agents_debate_qa_user_{uuid.uuid4().hex}"
    other_tenant = f"agents_debate_qa_other_{uuid.uuid4().hex}"
    failure_tenant = f"agents_debate_qa_fail_{uuid.uuid4().hex}"
    prior_marker = f"Prior-debate marker {uuid.uuid4()}"
    other_thread_marker = f"Same-user different-thread marker {uuid.uuid4()}"
    other_user_marker = f"Other-user marker {uuid.uuid4()}"
    other_tenant_marker = f"Other-tenant marker {uuid.uuid4()}"

    clients: list[MemoryClient] = []
    with engine.connect() as connection:
        outer = connection.begin()
        try:
            from extensions.memory.repo import MemoryRepo

            repo = MemoryRepo.bound(connection)
            with patch.object(MemoryClient, "_create_repo", return_value=repo):
                primary = MemoryClient(dsn=str(url), tenant=tenant, user=tenant)
                other_user = MemoryClient(
                    dsn=str(url), tenant=other_user_tenant, user=other_user_tenant
                )
                other_tenant_client = MemoryClient(
                    dsn=str(url), tenant=other_tenant, user=other_tenant
                )
            clients.extend((primary, other_user, other_tenant_client))
            _assert(primary.enabled, "Primary memory client did not enable against QA Postgres.")
            _assert(other_user.enabled, "Other-user QA client did not enable.")
            _assert(other_tenant_client.enabled, "Other-tenant QA client did not enable.")

            first_id = primary.start_investigation("agents_debate live boundary probe")
            _assert(first_id, "Investigation creation failed.")
            _assert(
                primary.record_finding(
                    claim=prior_marker,
                    agent_name="QA agent",
                    stance="support",
                    evidence="transaction-isolated test evidence",
                ),
                "Finding write failed.",
            )
            _assert(
                primary.record_citation(
                    claim=prior_marker,
                    agent_name="QA agent",
                    citation_source="https://example.invalid/qa-boundary-source",
                    citation_type="url",
                    citation_details={"purpose": "rollback-isolated boundary test"},
                    confidence=0.9,
                ),
                "Citation provenance write failed.",
            )
            first_summary = primary.get_debate_summary()
            _assert(prior_marker in str(first_summary), "Real-repo recall lost the finding.")

            _assert(
                other_user.start_investigation("other user isolation probe"),
                "Other-user investigation creation failed.",
            )
            _assert(
                other_user.record_finding(other_user_marker, "Other user"),
                "Other-user finding write failed.",
            )
            _assert(
                other_tenant_client.start_investigation("other tenant isolation probe"),
                "Other-tenant investigation creation failed.",
            )
            _assert(
                other_tenant_client.record_finding(other_tenant_marker, "Other tenant"),
                "Other-tenant finding write failed.",
            )

            second_id = primary.start_investigation("follow-up debate")
            _assert(second_id and second_id != first_id, "Second investigation was not distinct.")
            _assert(
                primary.record_finding(
                    other_thread_marker,
                    "QA agent",
                    evidence="same tenant/user, separate investigation thread",
                ),
                "Same-user second-thread finding write failed.",
            )
            first_thread_recall = primary.recall_investigation(first_id)
            second_thread_recall = primary.recall_investigation(second_id)
            _assert(prior_marker in str(first_thread_recall), "Thread A lost its own marker.")
            _assert(
                other_thread_marker not in str(first_thread_recall),
                "Thread A recall leaked Thread B's marker.",
            )
            _assert(
                other_thread_marker in str(second_thread_recall), "Thread B lost its own marker."
            )
            _assert(
                prior_marker not in str(second_thread_recall),
                "Thread B recall leaked Thread A's marker.",
            )
            prior_claims = primary.get_relevant_claims("prior-debate marker", max_claims=20)
            recalled_text = "\n".join(str(row.get("claim", "")) for row in prior_claims)
            _assert(
                prior_marker in recalled_text, "Cross-investigation fallback lost prior marker."
            )
            _assert(other_user_marker not in recalled_text, "Cross-user data leaked into recall.")
            _assert(
                other_tenant_marker not in recalled_text, "Cross-tenant data leaked into recall."
            )

            print(
                "PASS: actual MemoryRepo startup probe, investigation, finding, citation, and recall"
            )
            print("PASS: same-user, same-tenant investigation thread isolation")
            print("PASS: cross-investigation fallback and tenant/user isolation")

            graph_marker = f"Graph speech marker {uuid.uuid4()}"
            prior_outputs = os.environ.get("AGENTS_DEBATE_OUTPUTS_DIR")
            with tempfile.TemporaryDirectory(prefix="agents-debate-memory-qa-") as output_dir:
                os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = output_dir
                try:
                    debate_one, provider_one, memory_enabled_one, memory_log_one = (
                        _run_database_backed_debate(
                            repo,
                            dsn=str(url),
                            tenant=tenant,
                            user=tenant,
                            topic="First database-backed debate",
                            reply=graph_marker,
                        )
                    )
                    _assert(debate_one.get("success"), "First orchestrated debate failed.")
                    _assert(provider_one.instructions, "First provider was not called.")
                    _assert(
                        memory_enabled_one,
                        f"Memory degraded during a healthy DB-backed debate: {memory_log_one[-1200:]}",
                    )

                    debate_two, provider_two, memory_enabled_two, memory_log_two = (
                        _run_database_backed_debate(
                            repo,
                            dsn=str(url),
                            tenant=tenant,
                            user=tenant,
                            topic="Second database-backed debate",
                            reply="A fresh scripted reply",
                        )
                    )
                    _assert(debate_two.get("success"), "Second orchestrated debate failed.")
                    _assert(provider_two.instructions, "Second provider was not called.")
                    _assert(
                        memory_enabled_two,
                        f"Memory degraded during the second healthy debate: {memory_log_two[-1200:]}",
                    )
                    _assert(
                        graph_marker in provider_two.instructions[0],
                        "Prior real-DB debate speech did not reach the next provider prompt.",
                    )
                    print(
                        "PASS: two orchestrated debates wrote and recalled speech through real Postgres"
                    )

                    failure_marker = (
                        f"Speech survives injected Postgres write failure {uuid.uuid4()}"
                    )
                    (
                        failed_debate,
                        failed_provider,
                        memory_enabled_after_failure,
                        failure_log,
                    ) = _run_database_backed_debate(
                        repo,
                        dsn=str(url),
                        tenant=failure_tenant,
                        user=failure_tenant,
                        topic="Database finding-write failure probe",
                        reply=failure_marker,
                    )
                    _assert(
                        failed_debate.get("success"), "Debate failed after memory write refusal."
                    )
                    _assert(
                        failed_debate.get("conclusion"),
                        "Judge conclusion was lost after memory write refusal.",
                    )
                    _assert(
                        failed_provider.instructions, "Provider was not called in failure probe."
                    )
                    _assert(
                        failure_marker
                        in "\n".join(
                            str(message.get("content", ""))
                            for message in failed_debate["state"]["messages"]
                        ),
                        "Speech was lost when Postgres rejected memory persistence.",
                    )
                    # One failed write no longer turns memory off; the result says partial.
                    _assert(
                        failed_debate.get("memory") == "partial",
                        "Run result did not report memory as partial after a Postgres write "
                        f"failure: {failure_log[-1200:]}",
                    )
                    print(
                        "PASS: post-speech Postgres finding-write failure degraded memory while debate speech/conclusion survived"
                    )

                    persisted_findings = (
                        connection.execute(
                            text(
                                "SELECT status, summary FROM agents_memory.findings "
                                "WHERE tenant = :tenant ORDER BY created_at"
                            ),
                            {"tenant": failure_tenant},
                        )
                        .mappings()
                        .all()
                    )
                    _assert(
                        len(persisted_findings) == 1,
                        "The partial-write probe did not preserve exactly the first finding.",
                    )
                    _assert(
                        persisted_findings[0]["status"] == "open"
                        and failure_marker in persisted_findings[0]["summary"],
                        "The first speech was not retained as an open finding.",
                    )
                    _assert(
                        failed_debate["conclusion"] not in str(persisted_findings),
                        "The failed Judge conclusion appeared as persisted memory.",
                    )
                    finding_event_count = connection.execute(
                        text(
                            "SELECT count(*) FROM agents_memory.investigation_events "
                            "WHERE tenant = :tenant AND verb = 'finding_recorded'"
                        ),
                        {"tenant": failure_tenant},
                    ).scalar_one()
                    _assert(
                        finding_event_count == 1,
                        "A rolled-back failed conclusion event remained in the event log.",
                    )
                    print(
                        "PASS: partial memory contains the open speech only; failed conclusion event/projection absent"
                    )

                    # The QA trigger is one-shot (backed by a non-transactional
                    # sequence), so the next fresh client/debate observes the
                    # recovered database without needing runtime DDL privileges.
                    recovery_marker = f"Recovered memory write {uuid.uuid4()}"
                    (
                        recovered_debate,
                        recovered_provider,
                        memory_enabled_after_recovery,
                        recovery_log,
                    ) = _run_database_backed_debate(
                        repo,
                        dsn=str(url),
                        tenant=failure_tenant,
                        user=failure_tenant,
                        topic="Memory recovery after transient write failure",
                        reply=recovery_marker,
                    )
                    _assert(
                        recovered_debate.get("success"),
                        "The debate failed after the injected memory failure was removed.",
                    )
                    _assert(
                        recovered_provider.instructions,
                        "Recovery provider was not called.",
                    )
                    _assert(
                        memory_enabled_after_recovery,
                        "A fresh client did not recover memory after the database failure cleared: "
                        f"{recovery_log[-1200:]}",
                    )
                    recovered_findings = (
                        connection.execute(
                            text(
                                "SELECT status, summary FROM agents_memory.findings "
                                "WHERE tenant = :tenant"
                            ),
                            {"tenant": failure_tenant},
                        )
                        .mappings()
                        .all()
                    )
                    _assert(
                        any(
                            row["status"] == "open" and recovery_marker in row["summary"]
                            for row in recovered_findings
                        ),
                        "The recovered speech was not persisted as an open finding.",
                    )
                    _assert(
                        any(
                            row["status"] == "decided"
                            and recovered_debate["conclusion"] in row["summary"]
                            for row in recovered_findings
                        ),
                        "The recovered Judge conclusion was not persisted as decided.",
                    )
                    print(
                        "PASS: fresh debate restored memory writes after the injected DB failure cleared"
                    )
                finally:
                    if prior_outputs is None:
                        os.environ.pop("AGENTS_DEBATE_OUTPUTS_DIR", None)
                    else:
                        os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = prior_outputs
        finally:
            for client in clients:
                client.close()
            outer.rollback()

    with engine.connect() as verification:
        remaining = verification.execute(
            text(
                "SELECT count(*) FROM agents_memory.investigation_events "
                "WHERE tenant IN (:a, :b, :c, :d)"
            ),
            {"a": tenant, "b": other_user_tenant, "c": other_tenant, "d": failure_tenant},
        ).scalar_one()
    engine.dispose()
    _assert(remaining == 0, "QA boundary writes remained after outer transaction rollback.")
    print("PASS: outer transaction rollback left zero probe events")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
