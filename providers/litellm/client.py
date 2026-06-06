"""LiteLLM Proxy provider using Anthropic-compatible messages endpoints."""

from __future__ import annotations

from typing import Any

import httpx

from providers.anthropic_messages import AnthropicMessagesTransport
from providers.base import ProviderConfig
from providers.defaults import LITELLM_DEFAULT_BASE


class LiteLLMProvider(AnthropicMessagesTransport):
    """LiteLLM Proxy at ``/v1/messages`` and ``/v1/messages/count_tokens``."""

    def __init__(self, config: ProviderConfig):
        super().__init__(
            config,
            provider_name="LITELLM",
            default_base_url=LITELLM_DEFAULT_BASE,
        )

    def _request_headers(self, request: Any | None = None) -> dict[str, str]:
        headers = super()._request_headers(request=request)
        headers.update(
            {
                "Accept": "text/event-stream",
                "Authorization": f"Bearer {self._api_key}",
                "anthropic-version": "2023-06-01",
            }
        )
        return headers

    async def count_tokens(self, request: Any) -> int | None:
        """Delegate token counting to LiteLLM when available."""
        body = self._build_request_body(request, thinking_enabled=False)
        response: httpx.Response | None = None
        try:
            response = await self._client.post(
                "/messages/count_tokens",
                json=body,
                headers=self._request_headers(request=request),
            )
            if response.status_code != 200:
                return None
            payload = response.json()
            if not isinstance(payload, dict):
                return None
            input_tokens = payload.get("input_tokens")
            return input_tokens if isinstance(input_tokens, int) else None
        except Exception:
            return None
        finally:
            if response is not None and not response.is_closed:
                await response.aclose()

