from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import settings


def extract_json_object(payload: str) -> dict[str, Any]:
    text = payload.strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and len(parsed) == 1:
            inner_value = next(iter(parsed.values()))
            if isinstance(inner_value, str):
                inner_text = inner_value.strip()
                if inner_text.startswith("{") and inner_text.endswith("}"):
                    return extract_json_object(inner_text)
        return parsed
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


class LLMClient:
    def complete_json_resilient(self, *, provider: str, prompt: str, model: str | None = None, system_prompt: str | None = None) -> tuple[dict[str, Any], str, str]:
        attempts = self._candidate_attempts(provider=provider, model=model)
        last_error: Exception | None = None
        for candidate_provider, candidate_model in attempts:
            try:
                payload, model_name = self.complete_json(
                    provider=candidate_provider,
                    model=candidate_model,
                    prompt=prompt,
                    system_prompt=system_prompt,
                )
                return payload, candidate_provider, model_name
            except Exception as exc:
                last_error = exc
                continue
        if last_error:
            raise last_error
        raise ValueError("No LLM provider is configured")

    def complete_json(self, *, provider: str, prompt: str, model: str | None = None, system_prompt: str | None = None) -> tuple[dict[str, Any], str]:
        timeout = settings.LLM_TIMEOUT_SECONDS
        if provider == "ollama":
            model_name = model or settings.OLLAMA_MODEL
            response = httpx.post(
                f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
                json={"model": model_name, "prompt": prompt, "stream": False, "format": "json"},
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json()
            return extract_json_object(payload.get("response", "")), model_name

        if provider in {"openai", "openai_compatible"}:
            if provider == "openai":
                base_url = settings.OPENAI_BASE_URL
                api_key = settings.OPENAI_API_KEY
                model_name = model or settings.OPENAI_MODEL
            else:
                base_url = settings.OPENAI_COMPATIBLE_BASE_URL
                api_key = settings.OPENAI_COMPATIBLE_API_KEY or settings.OPENAI_API_KEY
                model_name = model or settings.OPENAI_COMPATIBLE_MODEL
            if not api_key:
                raise ValueError(f"No API key configured for provider '{provider}'")
            response = httpx.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model_name,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt or "Return JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
            return extract_json_object(content), model_name

        if provider == "azure_foundry":
            endpoint = settings.AZURE_FOUNDRY_ENDPOINT
            api_key = settings.AZURE_FOUNDRY_API_KEY
            model_name = model or settings.AZURE_FOUNDRY_MODEL
            if not endpoint or not api_key:
                raise ValueError("Azure Foundry endpoint or API key is missing")
            base_url = endpoint.rstrip("/")
            if not base_url.endswith("/openai/v1"):
                base_url = f"{base_url}/openai/v1"
            response = httpx.post(
                f"{base_url}/chat/completions",
                headers={"api-key": api_key},
                json={
                    "model": model_name,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt or "Return JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
            return extract_json_object(content), model_name

        raise ValueError(f"Unsupported provider '{provider}'")

    def _candidate_attempts(self, *, provider: str, model: str | None) -> list[tuple[str, str | None]]:
        attempts: list[tuple[str, str | None]] = [(provider, model)]
        if settings.OLLAMA_BASE_URL:
            attempts.append(("ollama", settings.OLLAMA_MODEL))
        if settings.AZURE_FOUNDRY_ENDPOINT and settings.AZURE_FOUNDRY_API_KEY:
            attempts.append(("azure_foundry", settings.AZURE_FOUNDRY_MODEL))
        if settings.OPENAI_COMPATIBLE_BASE_URL and (settings.OPENAI_COMPATIBLE_API_KEY or settings.OPENAI_API_KEY):
            attempts.append(("openai_compatible", settings.OPENAI_COMPATIBLE_MODEL))
        if settings.OPENAI_API_KEY:
            attempts.append(("openai", settings.OPENAI_MODEL))

        deduped: list[tuple[str, str | None]] = []
        for item in attempts:
            if item not in deduped:
                deduped.append(item)
        return deduped
