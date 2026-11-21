"""Inclusive lower/upper boundaries for public configuration models (E16)."""

import pytest
from pydantic import SecretStr, ValidationError

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    FlowControlConfig,
    MemoryConfig,
    TerminationConfig,
    WorkspaceConfig,
)


@pytest.mark.parametrize("value", [1, 20])
def test_termination_max_rounds_accepts_both_inclusive_boundaries(value):
    assert TerminationConfig(max_rounds=value).max_rounds == value


@pytest.mark.parametrize("value", [0, 21])
def test_termination_max_rounds_rejects_values_outside_boundaries(value):
    with pytest.raises(ValidationError):
        TerminationConfig(max_rounds=value)


@pytest.mark.parametrize("field", ["consensus_threshold", "convergence_threshold"])
@pytest.mark.parametrize("value", [0.0, 1.0])
def test_termination_thresholds_accept_zero_and_one(field, value):
    assert getattr(TerminationConfig(**{field: value}), field) == value


@pytest.mark.parametrize("field", ["consensus_threshold", "convergence_threshold"])
@pytest.mark.parametrize("value", [-0.000001, 1.000001])
def test_termination_thresholds_reject_values_outside_zero_to_one(field, value):
    with pytest.raises(ValidationError):
        TerminationConfig(**{field: value})


@pytest.mark.parametrize("value", [1, 5])
def test_idle_rounds_accepts_both_inclusive_boundaries(value):
    assert TerminationConfig(idle_rounds=value).idle_rounds == value


@pytest.mark.parametrize("value", [0, 6])
def test_idle_rounds_rejects_values_outside_boundaries(value):
    with pytest.raises(ValidationError):
        TerminationConfig(idle_rounds=value)


@pytest.mark.parametrize("value", [0.0, 1.0])
def test_agent_temperature_accepts_zero_and_one(value):
    assert AgentConfig(temperature=value).temperature == value


@pytest.mark.parametrize("value", [-0.000001, 1.000001])
def test_agent_temperature_rejects_values_outside_zero_to_one(value):
    with pytest.raises(ValidationError):
        AgentConfig(temperature=value)


@pytest.mark.parametrize(
    ("factory", "field", "maximum"),
    [
        (AgentConfig, "name", 80),
        (AgentConfig, "role", 3000),
        (AgentConfig, "system_prompt", 12_000),
        (AgentConfig, "model", 200),
        (DebateConfig, "topic", 2_000),
        (DebateConfig, "description", 10_000),
        (DebateConfig, "model", 200),
        (DebateConfig, "api_key", 4_096),
        (FlowControlConfig, "provider", 100),
        (FlowControlConfig, "model", 200),
        (FlowControlConfig, "api_key", 4_096),
        (MemoryConfig, "dsn", 4_096),
        (MemoryConfig, "api_key", 4_096),
        (MemoryConfig, "tenant", 128),
        (MemoryConfig, "user", 128),
    ],
)
def test_string_field_length_boundaries_are_inclusive(factory, field, maximum):
    value = "x" * maximum
    required = {"topic": "topic"} if factory is DebateConfig and field != "topic" else {}
    if factory is DebateConfig and field == "topic":
        model = factory(topic=value)
        with pytest.raises(ValidationError):
            factory(topic=value + "x")
    else:
        model = factory(**required, **{field: value})
        with pytest.raises(ValidationError):
            factory(**required, **{field: value + "x"})
    actual = getattr(model, field)
    # Secret fields are SecretStr (RC-28); compare the wrapped value.
    assert (actual.get_secret_value() if isinstance(actual, SecretStr) else actual) == value


@pytest.mark.parametrize("timeout", [30, 600])
def test_debate_timeout_accepts_both_inclusive_boundaries(timeout):
    assert DebateConfig(topic="topic", timeout=timeout).timeout == timeout


@pytest.mark.parametrize("timeout", [29, 601])
def test_debate_timeout_rejects_values_outside_boundaries(timeout):
    with pytest.raises(ValidationError):
        DebateConfig(topic="topic", timeout=timeout)


def test_workspace_collection_counts_accept_each_inclusive_maximum():
    config = WorkspaceConfig(
        background_docs=["doc"] * 20,
        reference_links=["https://e.test"] * 50,
        initial_facts=["fact"] * 50,
    )
    assert len(config.background_docs) == 20
    assert len(config.reference_links) == 50
    assert len(config.initial_facts) == 50


def test_workspace_collection_counts_reject_maximum_plus_one():
    with pytest.raises(ValidationError):
        WorkspaceConfig(background_docs=["doc"] * 21)
    with pytest.raises(ValidationError):
        WorkspaceConfig(reference_links=["https://e.test"] * 51)
    with pytest.raises(ValidationError):
        WorkspaceConfig(initial_facts=["fact"] * 51)


@pytest.mark.parametrize(
    ("field", "maximum", "value"),
    [
        ("background_docs", 40_000, "x"),
        ("reference_links", 2_048, "u"),
        ("initial_facts", 4_000, "f"),
    ],
)
def test_workspace_item_length_boundaries_are_inclusive(field, maximum, value):
    accepted = value * maximum
    assert getattr(WorkspaceConfig(**{field: [accepted]}), field) == [accepted]
    with pytest.raises(ValidationError):
        WorkspaceConfig(**{field: [accepted + value]})


def test_debate_accepts_maximum_agent_count():
    agents = [AgentConfig(name=f"Agent {index}") for index in range(6)]
    assert len(DebateConfig(topic="topic", agents=agents).agents) == 6
