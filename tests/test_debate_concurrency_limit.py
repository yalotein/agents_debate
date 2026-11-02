"""The service process must bound active debates even across sessions."""

import json
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from threading import Barrier, Event

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import reset_message_gateway
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.utils.export import DebateExporter

from agents_debate.orchestrator import (
    MAX_CONCURRENT_DEBATES,
    _release_debate_slot,
    _try_acquire_debate_slot,
)


def test_process_wide_debate_slots_bound_active_runs():
    assert MAX_CONCURRENT_DEBATES == 2
    release = Event()
    started = [Event() for _ in range(MAX_CONCURRENT_DEBATES)]

    def invoke(index):
        assert _try_acquire_debate_slot()
        started[index].set()
        assert release.wait(timeout=3), "test did not release debate slot"
        _release_debate_slot()
        return index

    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DEBATES) as pool:
        futures = [pool.submit(invoke, index) for index in range(MAX_CONCURRENT_DEBATES)]
        assert all(event.wait(timeout=2) for event in started)
        assert _try_acquire_debate_slot() is False
        release.set()
        assert [future.result(timeout=2) for future in futures] == list(
            range(MAX_CONCURRENT_DEBATES)
        )

    # Slots are returned after both active debates finish.
    assert _try_acquire_debate_slot() is True
    _release_debate_slot()


def _process_slot_snapshot(result_queue):
    acquired = [_try_acquire_debate_slot() for _ in range(MAX_CONCURRENT_DEBATES)]
    extra_slot = _try_acquire_debate_slot()
    for acquired_slot in acquired:
        if acquired_slot:
            _release_debate_slot()
    result_queue.put((acquired, extra_slot))


def test_debate_slot_limit_is_process_local_not_aggregate():
    """Two workers each enforce their own cap, so aggregate capacity multiplies."""
    # The production deployment target is Debian/Linux. Fork inherits the
    # already-imported test process and avoids cold-starting the whole Python
    # dependency graph twice just to inspect a process-local semaphore.
    context = get_context("fork")
    result_queue = context.Queue()
    workers = [
        context.Process(target=_process_slot_snapshot, args=(result_queue,)) for _ in range(2)
    ]
    try:
        for worker in workers:
            worker.start()
        results = [result_queue.get(timeout=5) for _ in workers]
        for worker in workers:
            worker.join(timeout=5)
            assert worker.exitcode == 0
        assert results == [([True, True], False), ([True, True], False)]
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=5)
        result_queue.close()


def test_concurrent_graph_runs_isolate_threads_messages_conclusions_and_exports(
    tmp_path: Path, monkeypatch
):
    """Two overlapping real graph runs must never exchange transcript state."""
    reset_message_gateway()
    both_first_speakers_ready = Barrier(2)
    topics = {
        "topic-alpha": {"marker": "alpha-only-marker", "agents": ["AlphaFor", "AlphaAgainst"]},
        "topic-beta": {"marker": "beta-only-marker", "agents": ["BetaFor", "BetaAgainst"]},
    }

    class IsolatedAgent:
        def __init__(self, name, stance, role, marker, wait_for_overlap):
            self.name = name
            self.stance = stance
            self.role = role
            self.marker = marker
            self.wait_for_overlap = wait_for_overlap
            self.provider = None

        def generate_response(self, state, memory_context=None):
            if self.wait_for_overlap:
                both_first_speakers_ready.wait(timeout=5)
            return f"{self.marker} {self.name} speaking on {state['topic']}", []

    original_export = DebateExporter.export_to_json

    def export_to_topic_file(state, output_path=None, pretty=True, aborted=False):
        # Keep the real serializer and filesystem write, but route each run to
        # its own deterministic path rather than the timestamp-based default.
        destination = tmp_path / f"{state['topic']}.json"
        return original_export(state, output_path=str(destination), pretty=pretty, aborted=aborted)

    monkeypatch.setattr(DebateExporter, "export_to_json", staticmethod(export_to_topic_file))

    def run_one(topic, scenario):
        names = scenario["agents"]
        config = DebateConfig(
            topic=topic,
            agents=[
                AgentConfig(name=names[0], stance="support", role="supporter"),
                AgentConfig(name=names[1], stance="oppose", role="reviewer"),
            ],
            termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
        )
        agents = {
            name: IsolatedAgent(
                name=name,
                stance=config.agents[index].stance,
                role=config.agents[index].role,
                marker=scenario["marker"],
                wait_for_overlap=index == 0,
            )
            for index, name in enumerate(names)
        }
        orchestrator = DebateOrchestrator(use_provider_agent=True, post_speech_delay=0)
        orchestrator.setup(config, prebuilt_agents=agents)
        thread_id = orchestrator.thread_id
        result = orchestrator.run_debate()
        return thread_id, result

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {
            topic: pool.submit(run_one, topic, scenario) for topic, scenario in topics.items()
        }
        results = {topic: future.result(timeout=15) for topic, future in futures.items()}

    alpha_thread, alpha = results["topic-alpha"]
    beta_thread, beta = results["topic-beta"]
    assert alpha["success"] and beta["success"]
    assert alpha_thread != beta_thread

    message_ids = []
    for topic, result in (("topic-alpha", alpha), ("topic-beta", beta)):
        scenario = topics[topic]
        state = result["state"]
        transcript = json.dumps(state["messages"], ensure_ascii=False)
        conclusion = result["conclusion"]
        assert state["topic"] == topic
        assert scenario["marker"] in transcript
        assert topic in conclusion
        assert scenario["marker"] in conclusion
        other_topic = "topic-beta" if topic == "topic-alpha" else "topic-alpha"
        other_marker = topics[other_topic]["marker"]
        other_agents = topics[other_topic]["agents"]
        assert other_topic not in transcript and other_topic not in conclusion
        assert other_marker not in transcript and other_marker not in conclusion
        assert not any(name in transcript for name in other_agents)
        assert {
            m["agent_name"] for m in state["messages"] if m["agent_name"] in scenario["agents"]
        } == set(scenario["agents"])
        message_ids.extend(m["id"] for m in state["messages"])

        archive = json.loads((tmp_path / f"{topic}.json").read_text(encoding="utf-8"))
        assert archive["metadata"]["topic"] == topic
        assert {agent["name"] for agent in archive["agents"]} == set(scenario["agents"])
        archived_text = json.dumps(archive, ensure_ascii=False)
        assert scenario["marker"] in archived_text
        assert other_marker not in archived_text and other_topic not in archived_text

    assert len(message_ids) == len(set(message_ids))
