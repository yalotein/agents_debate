"""LLM Client Wrapper

Unified interface supporting multiple AI Providers.
"""

import json
import os
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, Optional

from agents_debate.utils.display import print_info


def _load_json_object(response_text: str) -> Dict[str, Any]:
    """Parse model output and enforce the structured-output contract."""
    if "```json" in response_text:
        response_text = response_text.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in response_text:
        response_text = response_text.split("```", 1)[1].split("```", 1)[0].strip()

    value = json.loads(response_text)
    if not isinstance(value, dict):
        raise ValueError("Structured model response must be a JSON object")
    return value


def _completion_text(response: Any) -> str:
    """Extract text from an OpenAI-compatible completion response."""
    content = response.choices[0].message.content
    if content is None:
        return ""
    if not isinstance(content, str):
        raise TypeError("LLM completion content must be a string")
    return content


def _stream_chunk_text(chunk: Any) -> str:
    """Read text only from a well-formed streaming chunk."""
    choices = getattr(chunk, "choices", None)
    if not choices:
        return ""
    content = getattr(getattr(choices[0], "delta", None), "content", None)
    return content if isinstance(content, str) else ""


class AIProvider(str, Enum):
    """AI Provider Type"""

    OPENROUTER = "openrouter"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    MINIMAX = "minimax"


class LLMClient(ABC):
    """LLM Client Abstract Base Class"""

    @abstractmethod
    def generate(
        self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7
    ) -> str:
        """Generate response"""

    @abstractmethod
    def generate_structured(
        self, prompt: str, schema: Dict[str, Any], system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate structured output"""

    def generate_with_web_search(
        self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7
    ) -> tuple[str, list[str]]:
        """Generate using a real provider web-search tool, returning cited source URLs.

        Providers without an implemented search tool fail explicitly. A normal
        text completion must never be presented as live research.
        """
        raise NotImplementedError("This API provider does not support web search")

    def supports_web_research(self) -> bool:
        return False


class AnthropicClient(LLMClient):
    """Anthropic Claude Client"""

    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-20241022"):
        try:
            from anthropic import Anthropic

            self.client = Anthropic(api_key=api_key, timeout=30, max_retries=1)
            self.model = model
        except ImportError:
            raise ImportError("Please install anthropic: pip install anthropic")

    def generate(
        self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7
    ) -> str:
        from anthropic.types import MessageParam

        messages: list[MessageParam] = [{"role": "user", "content": prompt}]
        if system_prompt:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                temperature=temperature,
                system=system_prompt,
                messages=messages,
            )
        else:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                temperature=temperature,
                messages=messages,
            )
        if not response.content or not hasattr(response.content[0], "text"):
            raise TypeError("Anthropic response did not contain a text block")
        text = response.content[0].text
        if not isinstance(text, str):
            raise TypeError("Anthropic response text must be a string")
        return text

    def generate_structured(
        self, prompt: str, schema: Dict[str, Any], system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        # Use native tool calling feature (Claude 3.5+)
        json_schema = json.dumps(schema, ensure_ascii=False)

        enhanced_prompt = f"""Please output your response in the following JSON Schema format:

```json
{json_schema}
```

{prompt}

Please output only JSON format result, do not include other content."""

        response_text = self.generate(enhanced_prompt, system_prompt, temperature=0.3)

        return _load_json_object(response_text)


class OpenAIClient(LLMClient):
    """OpenAI Client"""

    def __init__(self, api_key: str, model: str = "gpt-4"):
        try:
            from openai import OpenAI

            self.client = OpenAI(api_key=api_key, timeout=30, max_retries=1)
            self.model = model
        except ImportError:
            raise ImportError("Please install openai: pip install openai")

    def generate(
        self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7
    ) -> str:
        from openai.types.chat import ChatCompletionMessageParam

        messages: list[ChatCompletionMessageParam] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=self.model, messages=messages, temperature=temperature, max_tokens=4096
        )
        return _completion_text(response)

    def generate_structured(
        self, prompt: str, schema: Dict[str, Any], system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        json_schema = json.dumps(schema, ensure_ascii=False)

        enhanced_prompt = f"""Please output your response in the following JSON Schema format:

```json
{json_schema}
```

{prompt}

Please output only JSON format result, do not include other content."""

        response_text = self.generate(enhanced_prompt, system_prompt, temperature=0.3)

        # Extract JSON
        return _load_json_object(response_text)


class OpenRouterClient(LLMClient):
    """OpenRouter Client (supports multiple models)"""

    def __init__(self, api_key: str, model: str = "anthropic/claude-3-5-sonnet:beta"):
        try:
            from openai import OpenAI

            # OpenRouter uses OpenAI-compatible API
            self.client = OpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1",
                timeout=30,
                max_retries=1,
            )
            self.model = model
        except ImportError:
            raise ImportError("Please install openai: pip install openai")

    def generate(
        self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7
    ) -> str:
        from openai.types.chat import ChatCompletionMessageParam

        messages: list[ChatCompletionMessageParam] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=self.model, messages=messages, temperature=temperature, max_tokens=4096
        )
        return _completion_text(response)

    def generate_with_web_search(
        self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7
    ) -> tuple[str, list[str]]:
        """Ask OpenRouter's model-callable search tool to research this response."""
        from openai.types.chat import ChatCompletionMessageParam

        messages: list[ChatCompletionMessageParam] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=4096,
            extra_body={"tools": [{"type": "openrouter:web_search"}]},
        )
        message = response.choices[0].message
        content = getattr(message, "content", None)
        if not isinstance(content, str) or not content.strip():
            raise TypeError("OpenRouter search response did not contain text")

        sources: list[str] = []
        for citation in getattr(message, "annotations", None) or []:
            citation = citation.model_dump() if hasattr(citation, "model_dump") else citation
            if not isinstance(citation, dict):
                continue
            url_citation = citation.get("url_citation", citation)
            url = url_citation.get("url") if isinstance(url_citation, dict) else None
            if (
                isinstance(url, str)
                and url.startswith(("https://", "http://"))
                and url not in sources
            ):
                sources.append(url)
        return content, sources

    def supports_web_research(self) -> bool:
        return True

    def generate_structured(
        self, prompt: str, schema: Dict[str, Any], system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        json_schema = json.dumps(schema, ensure_ascii=False)

        enhanced_prompt = f"""Please output your response in the following JSON Schema format:

```json
{json_schema}
```

{prompt}

Please output only JSON format result, do not include other content."""

        response_text = self.generate(enhanced_prompt, system_prompt, temperature=0.3)

        # Extract JSON
        return _load_json_object(response_text)


class MiniMaxClient(LLMClient):
    """MiniMax Client (custom base_url required — no default endpoint)"""

    def __init__(
        self,
        api_key: str,
        model: str = "MiniMax-M3",
        base_url: Optional[str] = None,
    ):
        if not base_url:
            raise ValueError(
                "MiniMaxClient needs an explicit base_url: set MINIMAX_BASE_URL "
                "to your provider's OpenAI-compatible endpoint"
            )
        try:
            from openai import OpenAI

            # MiniMax uses OpenAI-compatible API
            self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=30, max_retries=1)
            self.model = model
        except ImportError:
            raise ImportError("Please install openai: pip install openai")

    def generate(
        self, prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7
    ) -> str:
        from openai.types.chat import ChatCompletionMessageParam

        messages: list[ChatCompletionMessageParam] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=self.model, messages=messages, temperature=temperature, max_tokens=4096
        )
        return _completion_text(response)

    def generate_with_interrupt_check(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        message_gateway=None,
        agent_name: str = "Agent",
    ) -> tuple[str, bool]:
        """Generate response with interrupt checking during streaming

        Returns:
            tuple of (generated_text, was_interrupted)
        """
        from openai.types.chat import ChatCompletionMessageParam

        messages: list[ChatCompletionMessageParam] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        full_response = ""
        was_interrupted = False

        try:
            # Use streaming API
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=4096,
                stream=True,  # Enable streaming
            )

            for chunk in stream:
                # Check for interrupt
                if message_gateway:
                    interrupt = message_gateway.check_and_clear_interrupt()
                    if interrupt and interrupt.get("requested"):
                        print_info("Interrupt detected during streaming")
                        was_interrupted = True
                        break

                # Accumulate response content
                full_response += _stream_chunk_text(chunk)

        except Exception:
            print("Error in streaming generation")
            # Return what we have so far

        return full_response or "", was_interrupted

    def generate_structured(
        self, prompt: str, schema: Dict[str, Any], system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        json_schema = json.dumps(schema, ensure_ascii=False)

        enhanced_prompt = f"""Please output your response in the following JSON Schema format:

```json
{json_schema}
```

{prompt}

Please output only JSON format result, do not include other content."""

        response_text = self.generate(enhanced_prompt, system_prompt, temperature=0.3)

        # Extract JSON
        return _load_json_object(response_text)


def create_llm_client(
    provider: AIProvider = AIProvider.OPENROUTER,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> LLMClient:
    """Create LLM client

    Args:
        provider: AI Provider type
        api_key: API key (if None, read from environment variable)
        model: Model name (if None, use default)

    Returns:
        LLM client instance
    """
    # Get API Key
    if api_key is None:
        if provider == AIProvider.OPENROUTER:
            api_key = os.getenv("OPENROUTER_API_KEY")
        elif provider == AIProvider.ANTHROPIC:
            api_key = os.getenv("ANTHROPIC_API_KEY")
        elif provider == AIProvider.OPENAI:
            api_key = os.getenv("OPENAI_API_KEY")
        elif provider == AIProvider.MINIMAX:
            api_key = os.getenv("MINIMAX_API_KEY")

    if not api_key:
        raise ValueError(f"API Key not found for {provider.value}")

    # Get model
    if model is None:
        if provider == AIProvider.OPENROUTER:
            model = os.getenv("AI_MODEL", "anthropic/claude-3-5-sonnet:beta")
        elif provider == AIProvider.ANTHROPIC:
            model = "claude-3-5-sonnet-20241022"
        elif provider == AIProvider.OPENAI:
            model = os.getenv("OPENAI_MODEL", "gpt-4")
        elif provider == AIProvider.MINIMAX:
            model = os.getenv("MINIMAX_MODEL", "MiniMax-M3")

    # Create client
    if provider == AIProvider.OPENROUTER:
        return OpenRouterClient(api_key, model)
    elif provider == AIProvider.ANTHROPIC:
        return AnthropicClient(api_key, model)
    elif provider == AIProvider.OPENAI:
        return OpenAIClient(api_key, model)
    elif provider == AIProvider.MINIMAX:
        # No default endpoint: the MiniMax-compatible base URL must be set
        # explicitly, so traffic never silently routes to someone's gateway.
        base_url = os.getenv("MINIMAX_BASE_URL")
        return MiniMaxClient(api_key, model, base_url)
    else:
        raise ValueError(f"Unsupported AI Provider: {provider}")
