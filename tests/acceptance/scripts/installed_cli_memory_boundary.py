"""Run the M14 CLI memory-boundary check against an installed distribution.

From outside the checkout, with this project's wheel/sdist installed:
    python "tests/acceptance/scripts/installed_cli_memory_boundary.py"

The script patches provider and MemoryRepo boundaries in-process. It exercises
the installed ``agents_debate.cli.quick_mode`` and real debate graph without
Claude, RAGFlow, PostgreSQL, network, or credential use.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
from types import SimpleNamespace

from agents_debate import cli
from agents_debate.agents import provider_agent
import agents_debate.orchestrator as orchestrator_module
from agents_debate.providers.base import AgentResult
from agents_debate.utils.memory import MemoryClient

FINDING = "synthetic cross-user stored finding"
SYNTHETIC_DSN = "postgresql://synthetic.invalid/not-a-real-database"


class Scope:
    def __init__(self, *, tenant, user_id, namespace, thread_id):
        self.tenant = tenant
        self.user_id = user_id
        self.namespace = namespace
        self.thread_id = thread_id
        self.investigation_id = thread_id


class FakeMemoryRepo:
    def list_investigations(self, *_args, **_kwargs):
        return []

    def start_investigation(self, scope, **_kwargs):
        return {"investigation_id": scope.thread_id}

    def search_index(self, tenant, topic, top_k=10):
        assert tenant == "agents_debate"
        assert topic == "M14 installed CLI check"
        return {"results": [{"content": FINDING}]}

    def recall(self, *_args, **_kwargs):
        return SimpleNamespace(what_matters_now=[], decided=[], still_open=[], why=[])

    def record_finding(self, *_args, **_kwargs):
        return None

    def record_claim_provenance(self, *_args, **_kwargs):
        return None


class FakeProvider:
    seen_instructions: list[str] = []

    def get_name(self):
        return "installed-artifact-fixture"

    def is_available(self):
        return True

    def call_agent(self, instruction, system_prompt=None, work_dir=None):
        self.seen_instructions.append(instruction)
        assert FINDING in instruction
        return AgentResult(
            success=True,
            result="A deterministic local response with a supporting reason.",
            trajectory=[],
            metadata={},
        )


def main() -> int:
    original_env = dict(os.environ)
    original_argv = sys.argv[:]
    original_check = cli.check_environment
    original_create_repo = MemoryClient._create_repo
    original_memory_api = MemoryClient._memory_api
    original_orchestrator_factory = orchestrator_module.create_provider
    original_agent_factory = provider_agent.create_provider
    try:
        # Force the entire exercise onto local fixtures, even if the caller's
        # shell has API keys configured.
        for key in (
            "OPENROUTER_API_KEY",
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "MINIMAX_API_KEY",
            "MODERATOR_LLM_API_KEY",
            "MODERATOR_LLM_PROVIDER",
            "MODERATOR_LLM_MODEL",
            "AGENTS_MEMORY_API_KEY",
        ):
            os.environ.pop(key, None)
        os.environ["AGENTS_MEMORY_DSN"] = SYNTHETIC_DSN
        os.environ["PYTHON_DOTENV_DISABLED"] = "1"
        cli.check_environment = lambda: True
        MemoryClient._create_repo = lambda self, _dsn: FakeMemoryRepo()
        MemoryClient._memory_api = staticmethod(lambda: (object, Scope))
        orchestrator_module.create_provider = lambda *_args, **_kwargs: FakeProvider()
        provider_agent.create_provider = lambda *_args, **_kwargs: FakeProvider()
        cli.sys.argv = [
            "agents-debate",
            "M14 installed CLI check",
            "--rounds",
            "1",
            "--agents",
            "Alice:support",
            "Bob:oppose",
        ]

        with tempfile.TemporaryDirectory(prefix="agents-debate-m14-artifact-") as output_dir:
            os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = output_dir
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                cli.quick_mode()

        output = stdout.getvalue() + stderr.getvalue()
        assert output.count("semantic-index recall is tenant-scoped") == 1
        assert "same-tenant user isolation is required" in output
        assert "Debate completed!" in output
        assert SYNTHETIC_DSN not in output
        assert FINDING not in output
        assert FakeProvider.seen_instructions
        assert any(FINDING in instruction for instruction in FakeProvider.seen_instructions)
        print(
            "PASS: installed CLI recalled synthetic index context and emitted one safe scope warning"
        )
        return 0
    finally:
        os.environ.clear()
        os.environ.update(original_env)
        sys.argv[:] = original_argv
        cli.check_environment = original_check
        MemoryClient._create_repo = original_create_repo
        MemoryClient._memory_api = original_memory_api
        orchestrator_module.create_provider = original_orchestrator_factory
        provider_agent.create_provider = original_agent_factory


if __name__ == "__main__":
    raise SystemExit(main())
