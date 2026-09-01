"""Live end-to-end verification: a real debate with agents_memory persistence.

Runs a minimal 2-agent / 1-round debate through the real orchestrator with
agents_memory enabled, then checks that findings / provenance actually landed
in the database and can be recalled.

Usage:
    export AGENTS_MEMORY_DSN=...          # agents_memory am_app DSN
    export PYTHONPATH=/path/to/agents_memory
    python examples/verify_memory_integration.py
"""

import os
import sys

from dotenv import load_dotenv

load_dotenv()

DSN = os.getenv("AGENTS_MEMORY_DSN")
if not DSN:
    print("Set AGENTS_MEMORY_DSN first (see docs/agents_memory_integration.md)")
    sys.exit(1)

try:
    sys.path.insert(0, os.environ.get("AGENTS_MEMORY_REPO", "/home/xiaozhou/Projects/agents_memory"))
    from extensions.memory.repo import MemoryRepo  # noqa: F401
except ImportError:
    print("agents_memory not importable — install it or set AGENTS_MEMORY_REPO")
    sys.exit(1)

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.orchestrator import DebateOrchestrator

config = DebateConfig(
    topic="Should AI agents share memory across debates?",
    agents=[
        AgentConfig(
            name="Pro-Share",
            stance="support",
            role="An engineer who believes shared memory makes agents more coherent",
        ),
        AgentConfig(
            name="Anti-Share",
            stance="oppose",
            role="A privacy engineer worried about cross-context contamination",
        ),
    ],
    termination=TerminationConfig(max_rounds=1),
)

orchestrator = DebateOrchestrator(
    use_provider_agent=True,
    provider_type="claude_code",
)
orchestrator.setup(config)

if not (orchestrator.memory_client and orchestrator.memory_client.enabled):
    print("FAIL: memory client not enabled (check DSN / PYTHONPATH)")
    sys.exit(1)

inv_id = orchestrator.memory_client.investigation_id
print(f"[verify] investigation: {inv_id}")

result = orchestrator.run_debate()
print(f"[verify] debate success: {result.get('success')}")

# --- Verify persistence ----------------------------------------------------
client = orchestrator.memory_client
recalled = client.recall_investigation()
findings = (recalled.get("what_matters_now") or []) + (recalled.get("decided") or [])

print(f"[verify] recalled {len(findings)} findings from agents_memory:")
for f in findings[:5]:
    print(f"   - {f}")

if result.get("success") and findings:
    print("E2E PASS: debate ran and memory persisted")
    sys.exit(0)
sys.exit("E2E INCOMPLETE: see output above")
