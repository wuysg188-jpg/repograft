"""Zero-SDK async multi-provider LLM client built purely on httpx."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from typing import Any, Literal

import httpx

Protocol = Literal["openai_compat", "gemini", "anthropic"]
ANTHROPIC_API_VERSION = "2026-10-21"


class LLMError(RuntimeError):
    """Raised when an LLM provider request fails or is misconfigured."""


@dataclass(frozen=True, slots=True)
class ProviderPreset:
    name: str
    protocol: Protocol
    base_url: str
    default_model: str
    api_key_env: str
    requires_key: bool
    description: str


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "deepseek": ProviderPreset(
        name="deepseek",
        protocol="openai_compat",
        base_url="https://api.deepseek.com/v1",
        default_model="deepseek-chat",
        api_key_env="DEEPSEEK_API_KEY",
        requires_key=True,
        description="DeepSeek-V4 series (OpenAI-compatible)",
    ),
    "openai": ProviderPreset(
        name="openai",
        protocol="openai_compat",
        base_url="https://api.openai.com/v1",
        default_model="gpt-6.2-sol",
        api_key_env="OPENAI_API_KEY",
        requires_key=True,
        description="OpenAI GPT-6 series",
    ),
    "gemini": ProviderPreset(
        name="gemini",
        protocol="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta",
        default_model="gemini-3.8-flash",
        api_key_env="GEMINI_API_KEY",
        requires_key=True,
        description="Google Gemini native generateContent API",
    ),
    "anthropic": ProviderPreset(
        name="anthropic",
        protocol="anthropic",
        base_url="https://api.anthropic.com/v1",
        default_model="claude-sonnet-5-6",
        api_key_env="ANTHROPIC_API_KEY",
        requires_key=True,
        description=f"Anthropic Claude Messages API ({ANTHROPIC_API_VERSION})",
    ),
    "qwen": ProviderPreset(
        name="qwen",
        protocol="openai_compat",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        default_model="qwen4-max",
        api_key_env="DASHSCOPE_API_KEY",
        requires_key=True,
        description="Alibaba DashScope Qwen4 series",
    ),
    "doubao": ProviderPreset(
        name="doubao",
        protocol="openai_compat",
        base_url="https://ark.cn-beijing.volces.com/api/v3",
        default_model="doubao-seed-2.1-pro",
        api_key_env="ARK_API_KEY",
        requires_key=True,
        description="ByteDance Volcano Ark Doubao-Seed 2.1 series",
    ),
    "glm": ProviderPreset(
        name="glm",
        protocol="openai_compat",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        default_model="glm-5.2",
        api_key_env="ZHIPU_API_KEY",
        requires_key=True,
        description="Zhipu GLM-5.2 series",
    ),
    "kimi": ProviderPreset(
        name="kimi",
        protocol="openai_compat",
        base_url="https://api.moonshot.cn/v1",
        default_model="kimi-k3",
        api_key_env="MOONSHOT_API_KEY",
        requires_key=True,
        description="Moonshot Kimi-K3 series",
    ),
    "ollama": ProviderPreset(
        name="ollama",
        protocol="openai_compat",
        base_url="http://localhost:11434/v1",
        default_model="qwen4:35b",
        api_key_env="OLLAMA_API_KEY",
        requires_key=False,
        description="Local Ollama server (no API key required)",
    ),
    "custom": ProviderPreset(
        name="custom",
        protocol="openai_compat",
        base_url="",
        default_model="",
        api_key_env="REPOGRAFT_API_KEY",
        requires_key=False,
        description="Any OpenAI-compatible endpoint via --base-url & --model",
    ),
}

_AUTO_DETECT_ORDER = ("deepseek", "gemini", "anthropic", "openai", "qwen", "doubao", "glm", "kimi")


@dataclass(frozen=True, slots=True)
class ResolvedProvider:
    provider: str
    protocol: Protocol
    base_url: str
    model: str
    api_key: str


def resolve_provider_config(
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
) -> ResolvedProvider:
    """Resolve provider settings from explicit flags and environment variables."""
    chosen = provider.strip().lower() if provider else None
    env_openai_base = os.getenv("OPENAI_BASE_URL", "").strip()
    env_global_key = os.getenv("REPOGRAFT_API_KEY", "").strip()

    if chosen is None:
        if base_url or env_openai_base:
            chosen = "custom"
        else:
            for name in _AUTO_DETECT_ORDER:
                preset = PROVIDER_PRESETS[name]
                if os.getenv(preset.api_key_env):
                    chosen = name
                    break
    if chosen is None:
        env_hints = ", ".join(PROVIDER_PRESETS[n].api_key_env for n in _AUTO_DETECT_ORDER)
        raise LLMError(
            "No LLM provider specified and no API key found in environment. "
            f"Pass --provider (e.g. deepseek/gemini/ollama) or set one of: {env_hints}."
        )

    if chosen not in PROVIDER_PRESETS:
        supported = ", ".join(PROVIDER_PRESETS)
        raise LLMError(f"Unknown provider {chosen!r}. Supported providers: {supported}.")

    preset = PROVIDER_PRESETS[chosen]
    resolved_base = (base_url or (env_openai_base if chosen == "custom" else "") or preset.base_url).rstrip("/")
    resolved_model = (model or os.getenv("REPOGRAFT_MODEL", "") or preset.default_model).strip()
    resolved_key = (
        api_key
        or env_global_key
        or os.getenv(preset.api_key_env, "")
        or ""
    ).strip()

    if not resolved_base:
        raise LLMError(
            f"Provider {chosen!r} requires a base URL. Pass --base-url or set OPENAI_BASE_URL."
        )
    if not resolved_model:
        raise LLMError(
            f"Provider {chosen!r} requires a model name. Pass --model or set REPOGRAFT_MODEL."
        )
    if preset.requires_key and not resolved_key:
        raise LLMError(
            f"Provider {chosen!r} requires an API key. "
            f"Set {preset.api_key_env} (or REPOGRAFT_API_KEY) or pass --api-key."
        )

    return ResolvedProvider(
        provider=chosen,
        protocol=preset.protocol,
        base_url=resolved_base,
        model=resolved_model,
        api_key=resolved_key,
    )


def _extract_openai_text(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LLMError(f"Malformed OpenAI-compatible response (missing choices): {str(data)[:300]}")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") in {None, "text"}
        ]
        return "".join(parts)
    raise LLMError(f"Unsupported OpenAI-compatible message content: {str(message)[:300]}")


def _extract_gemini_text(data: dict[str, Any]) -> str:
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise LLMError(f"Malformed Gemini response (missing candidates): {str(data)[:300]}")
    content = candidates[0].get("content") or {}
    parts = content.get("parts") or []
    texts: list[str] = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get("thought") is True:
            continue
        if isinstance(part.get("text"), str):
            texts.append(part["text"])
    if not texts:
        raise LLMError(f"Gemini returned no non-thought text parts: {str(data)[:300]}")
    return "".join(texts)


def _extract_anthropic_text(data: dict[str, Any]) -> str:
    content = data.get("content")
    if not isinstance(content, list) or not content:
        raise LLMError(f"Malformed Anthropic response (missing content): {str(data)[:300]}")
    texts = [
        block.get("text", "")
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    ]
    if not texts:
        raise LLMError(f"Anthropic returned no text blocks: {str(data)[:300]}")
    return "".join(texts)


class LLMClient:
    """Async multi-provider LLM client with retry/backoff and zero vendor SDKs."""

    def __init__(
        self,
        config: ResolvedProvider,
        *,
        timeout: float = 120.0,
        max_retries: int = 3,
        backoff_seconds: float = 1.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config
        self.provider = config.provider
        self.protocol = config.protocol
        self.base_url = config.base_url.rstrip("/")
        self.model = config.model
        self.api_key = config.api_key
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.backoff_seconds = backoff_seconds
        self._transport = transport

    def _build_request(
        self, messages: list[dict[str, str]], max_tokens: int
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        if self.protocol == "openai_compat":
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            body: dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "max_tokens": max_tokens,
            }
            return f"{self.base_url}/chat/completions", headers, body

        if self.protocol == "gemini":
            system_parts: list[dict[str, str]] = []
            contents: list[dict[str, Any]] = []
            for msg in messages:
                role = msg.get("role", "user")
                text = msg.get("content", "")
                if role == "system":
                    system_parts.append({"text": text})
                else:
                    gemini_role = "model" if role == "assistant" else "user"
                    contents.append({"role": gemini_role, "parts": [{"text": text}]})
            body = {
                "contents": contents,
                "generationConfig": {"maxOutputTokens": max_tokens},
            }
            if system_parts:
                body["systemInstruction"] = {"parts": system_parts}
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            }
            return f"{self.base_url}/models/{self.model}:generateContent", headers, body

        # anthropic native Messages API (omit manual temperature for 2026 models)
        system_chunks: list[str] = []
        non_system: list[dict[str, str]] = []
        for msg in messages:
            role = msg.get("role", "user")
            text = msg.get("content", "")
            if role == "system":
                system_chunks.append(text)
            else:
                non_system.append(
                    {"role": "assistant" if role == "assistant" else "user", "content": text}
                )
        body = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": non_system,
        }
        if system_chunks:
            body["system"] = "\n\n".join(system_chunks)
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
        }
        return f"{self.base_url}/messages", headers, body

    def _parse_response(self, data: dict[str, Any]) -> str:
        if self.protocol == "openai_compat":
            return _extract_openai_text(data)
        if self.protocol == "gemini":
            return _extract_gemini_text(data)
        return _extract_anthropic_text(data)

    async def complete(self, messages: list[dict[str, str]], max_tokens: int = 8192) -> str:
        """Send a chat completion request and return the raw text response."""
        url, headers, body = self._build_request(messages, max_tokens)
        last_error: str = ""
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            transport=self._transport,
        ) as client:
            for attempt in range(1, self.max_retries + 1):
                try:
                    response = await client.post(url, headers=headers, json=body)
                except httpx.RequestError as exc:
                    last_error = f"Network error contacting {self.provider} ({url}): {exc}"
                    if attempt < self.max_retries:
                        await asyncio.sleep(self.backoff_seconds * (2 ** (attempt - 1)))
                        continue
                    raise LLMError(last_error) from exc

                if response.status_code in {429, 500, 502, 503, 504}:
                    last_error = (
                        f"{self.provider} returned HTTP {response.status_code}: "
                        f"{response.text[:300]}"
                    )
                    if attempt < self.max_retries:
                        await asyncio.sleep(self.backoff_seconds * (2 ** (attempt - 1)))
                        continue
                    raise LLMError(
                        f"Exhausted {self.max_retries} attempts for {self.provider}: {last_error}"
                    )

                if response.status_code in {401, 403}:
                    raise LLMError(
                        f"Authentication failed for {self.provider} (HTTP {response.status_code}). "
                        f"Verify your API key ({PROVIDER_PRESETS[self.provider].api_key_env}) "
                        f"and endpoint {url}. Response: {response.text[:300]}"
                    )

                if response.is_error:
                    raise LLMError(
                        f"{self.provider} API error (HTTP {response.status_code}) at {url}: "
                        f"{response.text[:400]}"
                    )

                try:
                    data = response.json()
                except ValueError as exc:
                    raise LLMError(
                        f"{self.provider} returned invalid JSON at {url}: {response.text[:300]}"
                    ) from exc
                if not isinstance(data, dict):
                    raise LLMError(f"{self.provider} returned unexpected JSON payload type.")
                return self._parse_response(data)

        raise LLMError(last_error or f"{self.provider} completion failed.")
