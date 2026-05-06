from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_tasks_complete_returns_per_item_results(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [],
                "sections": [],
                "items": [{"id": "t1"}, {"id": "t2"}],
            }
        ]
    )

    def _sync_write(commands):
        client.write_calls.append(commands)
        return {
            "sync_status": {
                commands[0]["uuid"]: "ok",
                commands[1]["uuid"]: {"error": "already_completed"},
            }
        }

    client.sync_write = _sync_write
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["tasks", "complete", "t1", "t2"])

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "results": [
            {"ok": True, "task_id": "t1"},
            {"error": {"error": "already_completed"}, "ok": False, "task_id": "t2"},
        ]
    }
