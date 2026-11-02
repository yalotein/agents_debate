"""Verify real disposable-Postgres recall reaches the current GUI Result page."""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path
from streamlit.testing.v1 import AppTest


def main() -> int:
    required = ("AGENTS_MEMORY_DSN", "AGENTS_MEMORY_MIGRATE_DSN")
    if any(not os.environ.get(name) for name in required):
        raise RuntimeError("a disposable loopback agents_memory database is required")
    repo = Path(__file__).resolve().parents[3]
    old_outputs = os.environ.get("AGENTS_DEBATE_OUTPUTS_DIR")
    old_dotenv = os.environ.get("PYTHON_DOTENV_DISABLED")
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    marker = f"W12_DB_RECALL_{uuid.uuid4().hex}"
    foreign_marker = f"M10_OTHER_TENANT_{uuid.uuid4().hex}"

    # AppTest runs the same page_result() function as the product page. The
    # two orchestrated runs use the real agents_memory repo/database and only
    # script the provider speech so no model/network call is made.
    source = f"""
import sys
sys.path.insert(0, {str(repo)!r})
import streamlit as st
import uuid
from gui.app import page_result
from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, MemoryConfig, TerminationConfig
from agents_debate.core.message_gateway import reset_message_gateway
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.base import AgentResult

class ScriptedProvider:
    def __init__(self, reply):
        self.reply = reply
        self.instructions = []
    def call_agent(self, instruction, system_prompt=None, **kwargs):
        self.instructions.append(instruction)
        return AgentResult(success=True, result=self.reply, trajectory=[], metadata={{}})
    def stop(self):
        pass

if not st.session_state.get("_w12_runs_finished"):
    tenant = "agents_debate_qa_gui_" + uuid.uuid4().hex
    other_tenant = "agents_debate_qa_gui_other_" + uuid.uuid4().hex
    user = "w12_disposable_test"
    topic = "Cross-debate recall visible in GUI"
    old = ScriptedProvider({marker!r} + " was established in the prior investigation.")
    foreign = ScriptedProvider({foreign_marker!r} + " belongs to another tenant.")
    new = ScriptedProvider("The follow-up should use any earlier findings.")
    results = []
    orchestrators = []
    for provider, debate_topic, memory_tenant in (
        (old, topic, tenant),
        (foreign, topic, other_tenant),
        (new, topic, tenant),
    ):
        reset_message_gateway()
        participant = ProviderAgent(
            name="QA-Agent", persona="scripted test participant", provider=provider,
            stance="support",
        )
        config = DebateConfig(
            topic=debate_topic,
            agents=[AgentConfig(name="QA-Agent", stance="support", role="test participant")],
            termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
            memory=MemoryConfig(
                enabled=True, dsn=__import__("os").environ["AGENTS_MEMORY_DSN"],
                tenant=memory_tenant, user=user,
            ),
        )
        orchestrator = DebateOrchestrator(use_provider_agent=True)
        orchestrators.append(orchestrator)
        result = orchestrator.setup(
            config, prebuilt_agents={{participant.name: participant}}
        )
        outcome = orchestrator.run_debate()
        if not outcome.get("success"):
            raise AssertionError("a database-backed scripted debate failed")
        results.append((outcome, orchestrator))

    third_outcome, third_orchestrator = results[2]
    client = third_orchestrator.memory_client
    context = client.last_memory_summary if client else ""
    if {marker!r} not in context or {marker!r} not in new.instructions[0]:
        raise AssertionError("the same-tenant follow-up did not recall its prior finding")
    if {foreign_marker!r} in context or {foreign_marker!r} in new.instructions[0]:
        raise AssertionError("a cross-tenant finding leaked into the follow-up")
    if {marker!r} in foreign.instructions[0]:
        raise AssertionError("the other tenant received the first tenant's finding")
    result = third_outcome
    st.session_state.language = "English"
    st.session_state.debate_finished = True
    st.session_state.debate_result = {{
        "success": True,
        "state": result["state"],
        "conclusion": result["conclusion"],
        "summary": result["summary"],
        "memory": {{
            "enabled": bool(client and client.enabled),
            "investigation_id": client.investigation_id if client else None,
            "context_used": context,
        }},
    }}
    for item in orchestrators:
        if item.memory_client:
            item.memory_client.close()
    st.session_state._w12_runs_finished = True

page_result()
"""

    try:
        with tempfile.TemporaryDirectory(prefix="agents-debate-w12-gui-") as directory:
            outputs = Path(directory) / "outputs"
            outputs.mkdir()
            os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = str(outputs)
            app = AppTest.from_string(source, default_timeout=45).run()
            if app.exception:
                raise AssertionError("database-backed Result page raised an AppTest exception")
            visible_text = "\n".join(item.value for item in app.text)
            if marker not in visible_text:
                raise AssertionError("Result page did not render the recalled database finding")
            if foreign_marker in visible_text:
                raise AssertionError("Result page exposed a finding from another tenant")
            if not app.session_state.get("debate_result", {}).get("memory", {}).get("enabled"):
                raise AssertionError("Result page state did not retain enabled memory metadata")
            print(
                "{"
                '"status":"passed","database":"disposable loopback PostgreSQL",'
                '"provider":"scripted local fixture","debates":3,'
                '"cross_tenant_marker_hidden":true,'
                '"recalled_finding_visible_in_result":true,"app_exceptions":0}'
            )
            return 0
    finally:
        if old_outputs is None:
            os.environ.pop("AGENTS_DEBATE_OUTPUTS_DIR", None)
        else:
            os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = old_outputs
        if old_dotenv is None:
            os.environ.pop("PYTHON_DOTENV_DISABLED", None)
        else:
            os.environ["PYTHON_DOTENV_DISABLED"] = old_dotenv


if __name__ == "__main__":
    raise SystemExit(main())
