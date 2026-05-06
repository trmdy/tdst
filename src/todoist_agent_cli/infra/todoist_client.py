"""Todoist API transport."""

from __future__ import annotations

import json
import time
from collections.abc import Iterable
from typing import Any

import httpx

from todoist_agent_cli.config import Config
from todoist_agent_cli.errors import AuthError, RemoteError

MAX_RATE_LIMIT_RETRIES = 3
DEFAULT_RATE_LIMIT_WAIT_SECONDS = 5.0
MAX_RATE_LIMIT_WAIT_SECONDS = 60.0


class TodoistClient:
    """Small wrapper around Todoist API v1 sync transport."""

    def __init__(
        self,
        config: Config,
        *,
        client: httpx.Client | None = None,
    ) -> None:
        self._config = config
        self._client = client or httpx.Client(
            base_url=config.api_base_url,
            headers={"Authorization": f"Bearer {config.api_key}"},
            timeout=20.0,
        )

    def __enter__(self) -> TodoistClient:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def sync_read(self, resource_types: Iterable[str]) -> dict[str, Any]:
        return self._post_sync(
            {
                "sync_token": "*",
                "resource_types": json.dumps(list(resource_types)),
            }
        )

    def sync_write(self, commands: list[dict[str, Any]]) -> dict[str, Any]:
        return self._post_sync({"commands": json.dumps(commands)})

    def _post_sync(self, data: dict[str, str]) -> dict[str, Any]:
        for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
            try:
                response = self._client.post("/sync", data=data)
            except httpx.TimeoutException as exc:
                raise RemoteError("Todoist request timed out.") from exc
            except httpx.HTTPError as exc:
                raise RemoteError("Todoist request failed.") from exc

            if response.status_code != 429:
                break
            if attempt == MAX_RATE_LIMIT_RETRIES:
                raise RemoteError("Todoist API returned 429 after retrying.")
            time.sleep(_rate_limit_wait_seconds(response))

        if response.status_code == 401:
            raise AuthError("Todoist authentication failed.")
        if response.status_code >= 400:
            raise RemoteError(f"Todoist API returned {response.status_code}.")

        try:
            return response.json()
        except ValueError as exc:
            raise RemoteError("Todoist API returned invalid JSON.") from exc


def _rate_limit_wait_seconds(response: httpx.Response) -> float:
    retry_after = response.headers.get("retry-after")
    if retry_after is None:
        return DEFAULT_RATE_LIMIT_WAIT_SECONDS
    try:
        wait_seconds = float(retry_after)
    except ValueError:
        return DEFAULT_RATE_LIMIT_WAIT_SECONDS
    if wait_seconds < 0:
        return DEFAULT_RATE_LIMIT_WAIT_SECONDS
    return min(wait_seconds, MAX_RATE_LIMIT_WAIT_SECONDS)


def build_client() -> TodoistClient:
    return TodoistClient(Config.load())
