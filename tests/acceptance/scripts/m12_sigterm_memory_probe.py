"""Real loopback-Postgres SIGTERM interruption and memory recovery probe."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]
MEMORY_ROOT = ROOT.parent / "agents_memory"

DSN = os.getenv("AGENTS_MEMORY_TEST_QA_DSN", "").strip()
if not DSN:
    raise SystemExit("Set AGENTS_MEMORY_TEST_QA_DSN to a disposable loopback QA database")
try:
    URL = make_url(DSN)
except Exception as exc:
    raise SystemExit("AGENTS_MEMORY_TEST_QA_DSN is not a valid SQLAlchemy URL") from exc
if URL.host not in {"localhost", "127.0.0.1", "::1"}:
    raise SystemExit("Refusing non-loopback AGENTS_MEMORY_TEST_QA_DSN")
if not URL.database or not re.search(r"(?:^|[_-])(qa|test)(?:$|[_-])", URL.database, re.IGNORECASE):
    raise SystemExit("Database name must contain a delimited 'qa' or 'test' marker")
if not (ROOT.parent / "agents_memory").is_dir():
    raise SystemExit("Sibling agents_memory checkout is required for this probe")
if URL.drivername == "postgresql":
    URL = URL.set(drivername="postgresql+psycopg")
DSN = URL.render_as_string(hide_password=False)
TENANT = f"agents_debate_qa_interrupt_{uuid.uuid4().hex}"
USER = "sigterm-recovery-probe"
MARKER = f"Committed before SIGTERM {uuid.uuid4()}"
READY_NAME = "provider-b-ready"
CHILD = r"""import os, time
from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, MemoryConfig, TerminationConfig
from agents_debate.orchestrator import DebateOrchestrator, install_signal_reapers
from agents_debate.providers.base import AgentProvider, AgentResult
class Scripted(AgentProvider):
    def __init__(self, result=None, ready=None): self.result, self.ready = result, ready
    def get_name(self): return "qa-scripted"
    def is_available(self): return True
    def call_agent(self, instruction, system_prompt=None, work_dir=None):
        if self.ready:
            open(self.ready, "w").write("ready")
            while True: time.sleep(0.1)
        return AgentResult(success=True, result=self.result, trajectory=[], metadata={})
    def stop(self): pass
marker = os.environ["M12_MARKER"]
ready = os.environ["M12_READY"]
agents = [
    ProviderAgent(name="QA_A", persona="controlled test", provider=Scripted(marker), stance="support"),
    ProviderAgent(name="QA_B", persona="controlled test", provider=Scripted(ready=ready), stance="oppose"),
]
config = DebateConfig(
    topic="M12 SIGTERM after committed speech",
    agents=[AgentConfig(name=a.name, stance=a.stance, role=a.role) for a in agents],
    termination=TerminationConfig(max_rounds=1),
    memory=MemoryConfig(enabled=True, dsn=os.environ["AGENTS_MEMORY_TEST_QA_DSN"], tenant=os.environ["M12_TENANT"], user=os.environ["M12_USER"]),
)
install_signal_reapers()
orch = DebateOrchestrator(use_provider_agent=True, post_speech_delay=0)
orch.setup(config, prebuilt_agents={a.name: a for a in agents})
orch.run_debate()
"""

with tempfile.TemporaryDirectory(prefix="agents-debate-m12-sigterm-") as output_dir:
    ready_path = str(Path(output_dir) / READY_NAME)
    env = os.environ.copy()
    env.update(
        PYTHONPATH=os.pathsep.join((str(ROOT), str(MEMORY_ROOT))),
        AGENTS_DEBATE_OUTPUTS_DIR=output_dir,
        M12_MARKER=MARKER,
        M12_READY=ready_path,
        M12_TENANT=TENANT,
        M12_USER=USER,
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", CHILD],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not Path(ready_path).exists():
            if proc.poll() is not None:
                raise RuntimeError(f"child exited early ({proc.returncode}): {proc.stdout.read()}")
            time.sleep(0.05)
        if not Path(ready_path).exists():
            raise TimeoutError(f"second provider did not start: {proc.stdout.read()}")
        proc.send_signal(signal.SIGTERM)
        try:
            out, _ = proc.communicate(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
            raise TimeoutError(f"child shutdown exceeded 8s: {out}")
        if proc.returncode != -signal.SIGTERM:
            raise AssertionError(f"expected SIGTERM exit, got {proc.returncode}: {out}")

    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=3)

    archives = list(Path(output_dir).glob("*_aborted.json"))
    if len(archives) != 1:
        raise AssertionError(f"expected one aborted archive, found {len(archives)}")
    archive = json.loads(archives[0].read_text())
    messages = archive.get("messages", [])
    if archive.get("metadata", {}).get("status") != "aborted":
        raise AssertionError("archive did not report aborted after SIGTERM")
    if not any(MARKER in msg.get("content", "") for msg in messages):
        raise AssertionError("committed pre-SIGTERM speech missing from archive")
    if any("QA_B" == msg.get("agent") for msg in messages):
        raise AssertionError("blocked second provider speech was incorrectly committed")

    reader = r"""import importlib.util, os
from pathlib import Path
gui_path = Path(os.environ["M13_GUI_PATH"])
spec = importlib.util.spec_from_file_location("agents_debate_gui_after_sigterm", gui_path)
gui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gui)
result = gui._load_archived_result(os.environ["M13_ARCHIVE"])
assert result["archived"] is True
assert result["status"] == "aborted"
assert result["success"] is False
assert any(os.environ["M12_MARKER"] in m.get("content", "") for m in result["messages"])
print("PASS: fresh GUI process reopened the interrupted archive as aborted history")
"""
    reader_env = env.copy()
    reader_env["M13_GUI_PATH"] = str(ROOT / "gui" / "app.py")
    reader_env["M13_ARCHIVE"] = str(archives[0])
    reopened = subprocess.run(
        [sys.executable, "-c", reader],
        cwd=ROOT,
        env=reader_env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if reopened.returncode != 0:
        raise AssertionError(f"fresh GUI process failed to reopen archive: {reopened.stderr}")
    print(reopened.stdout.strip())

engine = create_engine(DSN, pool_pre_ping=True)
with engine.connect() as conn:
    findings = (
        conn.execute(
            text(
                "SELECT status, summary FROM agents_memory.findings WHERE tenant=:tenant ORDER BY created_at"
            ),
            {"tenant": TENANT},
        )
        .mappings()
        .all()
    )
if len(findings) != 1 or findings[0]["status"] != "open" or MARKER not in findings[0]["summary"]:
    raise AssertionError(f"expected only committed open speech in memory; got {findings}")
if any("conclusion" in row["summary"].lower() for row in findings):
    raise AssertionError("interrupted Judge conclusion appeared in memory")

from agents_debate.utils.memory import MemoryClient  # noqa: E402

recovered = MemoryClient(dsn=DSN, tenant=TENANT, user=USER)
try:
    if not recovered.enabled:
        raise AssertionError("fresh client did not recover after interrupted process exit")
    if not recovered.start_investigation("post-interruption recovery"):
        raise AssertionError("fresh client could not start a new investigation")
    if not recovered.record_finding("Recovered after SIGTERM", "QA recovery"):
        raise AssertionError("fresh client could not write after SIGTERM recovery")
finally:
    recovered.close()
    engine.dispose()
print("PASS: SIGTERM persisted only committed speech in an aborted archive and database")
print("PASS: blocked/incomplete speech and Judge conclusion did not appear as committed memory")
print("PASS: a fresh MemoryClient started and wrote a new investigation after process interruption")
