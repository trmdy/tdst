from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_tasks_reprioritize_sends_one_batch_write(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [],
                "sections": [],
                "items": [
                    {"id": "t1", "content": "One", "priority": 1},
                    {"id": "t2", "content": "Two", "priority": 4},
                ],
            }
        ]
    )

    def _sync_write(commands):
        client.write_calls.append(commands)
        return {"sync_status": {command["uuid"]: "ok" for command in commands}}

    client.sync_write = _sync_write
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["tasks", "reprioritize", "t1=3", "t2=2"])

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "results": [
            {"ok": True, "task_id": "t1"},
            {"ok": True, "task_id": "t2"},
        ]
    }
    assert len(client.write_calls) == 1
    assert [command["args"] for command in client.write_calls[0]] == [
        {"id": "t1", "priority": 3},
        {"id": "t2", "priority": 2},
    ]


def test_tasks_reprioritize_accepts_json_stdin(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [],
                "sections": [],
                "items": [{"id": "t1", "content": "One", "priority": 1}],
            }
        ]
    )
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(
        app,
        ["tasks", "reprioritize", "--stdin", "--dry-run"],
        input='{"updates": [{"id": "t1", "priority": 4}]}',
    )

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "action": "reprioritize",
        "dry_run": True,
        "results": [
            {
                "after_priority": 4,
                "before_priority": 1,
                "content": "One",
                "dry_run": True,
                "ok": True,
                "task_id": "t1",
            }
        ],
    }
    assert client.write_calls == []
