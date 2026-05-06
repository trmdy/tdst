from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_tasks_add_resolves_project_and_section_and_returns_created_task(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [{"id": "p1", "name": "Tobber"}],
                "sections": [{"id": "s1", "name": "Today", "project_id": "p1"}],
                "items": [],
            },
            {
                "projects": [{"id": "p1", "name": "Tobber"}],
                "sections": [{"id": "s1", "name": "Today", "project_id": "p1"}],
                "items": [
                    {"id": "t1", "content": "Ship it", "project_id": "p1", "section_id": "s1"}
                ],
            },
        ],
        sync_writes=[
            {"sync_status": {"any": "ignored"}, "temp_id_mapping": {}},
        ],
    )

    def _sync_write(commands):
        client.write_calls.append(commands)
        temp_id = commands[0]["temp_id"]
        command_uuid = commands[0]["uuid"]
        return {"sync_status": {command_uuid: "ok"}, "temp_id_mapping": {temp_id: "t1"}}

    client.sync_write = _sync_write
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(
        app,
        ["tasks", "add", "Ship it", "--project", "Tobber", "--section", "Today", "--label", "work"],
    )

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["id"] == "t1"
    assert client.write_calls[0][0]["args"]["project_id"] == "p1"
    assert client.write_calls[0][0]["args"]["section_id"] == "s1"
    assert client.write_calls[0][0]["args"]["labels"] == ["work"]
