from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_tasks_update_sends_update_and_move(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [{"id": "p1", "name": "Old"}, {"id": "p2", "name": "New"}],
                "sections": [{"id": "s2", "name": "Doing", "project_id": "p2"}],
                "items": [
                    {
                        "id": "t1",
                        "content": "Old content",
                        "project_id": "p1",
                        "section_id": None,
                    }
                ],
            },
            {
                "projects": [{"id": "p2", "name": "New"}],
                "sections": [{"id": "s2", "name": "Doing", "project_id": "p2"}],
                "items": [
                    {
                        "id": "t1",
                        "content": "New content",
                        "project_id": "p2",
                        "section_id": "s2",
                    }
                ],
            },
        ]
    )

    def _sync_write(commands):
        client.write_calls.append(commands)
        return {"sync_status": {command["uuid"]: "ok" for command in commands}}

    client.sync_write = _sync_write
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(
        app,
        [
            "tasks",
            "update",
            "t1",
            "--content",
            "New content",
            "--project",
            "New",
            "--section",
            "Doing",
        ],
    )

    assert result.exit_code == 0
    assert json.loads(result.stdout)["project_id"] == "p2"
    assert len(client.write_calls[0]) == 2
    assert client.write_calls[0][0]["type"] == "item_update"
    assert client.write_calls[0][1]["type"] == "item_move"
    assert client.write_calls[0][1]["args"]["section_id"] == "s2"
