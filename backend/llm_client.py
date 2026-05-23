"""Provider-agnostic OpenAI-compatible chat completion client.

Works with NVIDIA NIM, OpenAI, Anthropic (via compat shim), or any other
provider that exposes the `/chat/completions` shape.
"""
import httpx
from typing import Optional


class LLMClient:
    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    async def complete(
        self,
        messages: list[dict],
        temperature: float = 0.9,
        max_tokens: int = 300,
        stop: Optional[list[str]] = None,
    ) -> str:
        async with httpx.AsyncClient(timeout=30.0) as http:
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if stop:
                payload["stop"] = stop
            r = await http.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
