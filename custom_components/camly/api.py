"""The few calls of the Camly API this integration makes (https://platform.camly.ai/docs)."""

from __future__ import annotations

import asyncio
import base64
from typing import Any

import aiohttp

TIMEOUT = aiohttp.ClientTimeout(total=60)


class CamlyError(Exception):
    """An error answer from the API, or no answer at all."""

    def __init__(self, message: str, status: int | None = None, code: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


class CamlyAuthError(CamlyError):
    """The key is missing, wrong or revoked."""


class CamlyClient:
    def __init__(self, session: aiohttp.ClientSession, api_key: str, base_url: str) -> None:
        self._session = session
        self._key = api_key
        self._base = base_url.rstrip("/")

    async def _request(self, method: str, path: str, json: dict | None = None) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._key}", "User-Agent": "camly-homeassistant/2.0.0"}
        try:
            async with self._session.request(method, f"{self._base}{path}", json=json, headers=headers,
                                             timeout=TIMEOUT) as resp:
                try:
                    body = await resp.json(content_type=None)
                except ValueError:
                    body = {}
                if resp.status < 400:
                    return body
                error = (body or {}).get("error") or {}
                message = error.get("message") or f"HTTP {resp.status}"
                if resp.status in (401, 403):
                    raise CamlyAuthError(message, resp.status, error.get("code"))
                raise CamlyError(message, resp.status, error.get("code"))
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise CamlyError(f"Camly could not be reached: {err}") from err

    async def balance(self) -> dict[str, Any]:
        """Also the cheapest way to check a key."""
        return await self._request("GET", "/v1/balance")

    async def check(self, config: dict[str, Any], image: bytes) -> dict[str, Any]:
        """One picture, one configuration: the run, with its result."""
        return await self._request("POST", "/v1/runs", {"config": config, "image": base64.b64encode(image).decode()})
