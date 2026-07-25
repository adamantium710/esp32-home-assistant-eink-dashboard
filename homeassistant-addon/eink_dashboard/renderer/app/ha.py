from __future__ import annotations

from typing import Any

import httpx


class HomeAssistantError(RuntimeError):
    """Raised when Home Assistant cannot provide a state snapshot."""


class HomeAssistantClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.transport = transport

    async def fetch_states(self) -> dict[str, dict[str, Any]]:
        if not self.token:
            raise HomeAssistantError("HA_TOKEN is not configured")
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                response = await client.get(
                    f"{self.base_url}/api/states",
                    headers={"Authorization": f"Bearer {self.token}"},
                )
                response.raise_for_status()
                values = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HomeAssistantError(str(exc)) from exc
        if not isinstance(values, list):
            raise HomeAssistantError("Home Assistant returned a non-list state payload")
        return {
            item["entity_id"]: item
            for item in values
            if isinstance(item, dict) and isinstance(item.get("entity_id"), str)
        }
