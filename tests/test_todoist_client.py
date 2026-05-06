from __future__ import annotations

import httpx

from todoist_agent_cli.config import Config
from todoist_agent_cli.infra import todoist_client
from todoist_agent_cli.infra.todoist_client import TodoistClient


def test_sync_write_retries_429_with_retry_after(monkeypatch):
    calls = []
    sleeps = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after": "0.25"})
        return httpx.Response(200, json={"sync_status": {"u1": "ok"}})

    monkeypatch.setattr(todoist_client.time, "sleep", sleeps.append)
    http_client = httpx.Client(
        base_url="https://api.todoist.test/api/v1",
        transport=httpx.MockTransport(handler),
    )

    client = TodoistClient(Config(api_key="token"), client=http_client)

    assert client.sync_write([{"uuid": "u1"}]) == {"sync_status": {"u1": "ok"}}
    assert len(calls) == 2
    assert sleeps == [0.25]
