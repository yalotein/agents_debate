"""Offline contract tests for provider SDK adapters."""

from types import SimpleNamespace

import pytest

from agents_debate.utils.llm import (
    AnthropicClient,
    MiniMaxClient,
    OpenAIClient,
    OpenRouterClient,
    _completion_text,
    _load_json_object,
    _stream_chunk_text,
)


class FakeOpenAICompletions:
    def __init__(self, content="generated"):
        self.content = content
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))]
        )


class FakeAnthropicMessages:
    def __init__(self, text="generated"):
        self.text = text
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(content=[SimpleNamespace(text=self.text)])


@pytest.mark.parametrize(
    "client_type",
    [OpenAIClient, OpenRouterClient, MiniMaxClient],
)
def test_openai_compatible_clients_send_typed_messages(client_type):
    client = object.__new__(client_type)
    completions = FakeOpenAICompletions()
    client.client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    client.model = "test-model"

    assert client.generate("question", system_prompt="rules") == "generated"
    assert completions.kwargs["messages"] == [
        {"role": "system", "content": "rules"},
        {"role": "user", "content": "question"},
    ]


def test_anthropic_client_omits_system_when_not_configured():
    client = object.__new__(AnthropicClient)
    messages = FakeAnthropicMessages()
    client.client = SimpleNamespace(messages=messages)
    client.model = "test-model"

    assert client.generate("question") == "generated"
    assert messages.kwargs["messages"] == [{"role": "user", "content": "question"}]
    assert "system" not in messages.kwargs


@pytest.mark.parametrize(
    "response, expected",
    [
        ('{"answer": 42}', {"answer": 42}),
        ('```json\n{"answer": 42}\n```', {"answer": 42}),
    ],
)
def test_structured_output_parser_accepts_json_objects(response, expected):
    assert _load_json_object(response) == expected


@pytest.mark.parametrize("response", ['["not", "an", "object"]', '"scalar"', "null"])
def test_structured_output_parser_rejects_non_object_json(response):
    with pytest.raises(ValueError, match="JSON object"):
        _load_json_object(response)


def test_provider_response_extractors_validate_shapes():
    assert (
        _completion_text(
            SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None))])
        )
        == ""
    )
    with pytest.raises(TypeError, match="must be a string"):
        _completion_text(
            SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=["block"]))])
        )

    chunk = SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="piece"))])
    assert _stream_chunk_text(chunk) == "piece"
    assert _stream_chunk_text(("unexpected", object())) == ""
