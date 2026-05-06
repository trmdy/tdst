from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_tasks_delete_requires_yes(monkeypatch, runner):
    client = FakeClient()
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["tasks", "delete", "t1"])

    assert result.exit_code == 10
    assert "Delete is blocked" in result.stderr


def test_tasks_delete_returns_results(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [],
                "sections": [],
                "items": [{"id": "t1"}],
            }
        ]
    )

    def _sync_write(commands):
        client.write_calls.append(commands)
        return {"sync_status": {commands[0]["uuid"]: "ok"}}

    client.sync_write = _sync_write
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["tasks", "delete", "t1", "--yes"])

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"results": [{"ok": True, "task_id": "t1"}]}
