from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_tasks_list_excludes_closed_and_sorts(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [],
                "sections": [],
                "items": [
                    {"id": "3", "content": "closed", "checked": True, "child_order": 1},
                    {
                        "id": "2",
                        "content": "second",
                        "checked": False,
                        "child_order": 2,
                        "added_at": "2026-04-01T00:00:00Z",
                    },
                    {
                        "id": "1",
                        "content": "first",
                        "checked": False,
                        "child_order": 1,
                        "added_at": "2026-04-01T00:00:00Z",
                    },
                ],
            }
        ]
    )
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["tasks", "list"])

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert [task["id"] for task in payload] == ["1", "2"]


def test_tasks_list_filters_by_label(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [],
                "sections": [],
                "items": [
                    {"id": "1", "content": "a", "labels": ["work"]},
                    {"id": "2", "content": "b", "labels": ["home"]},
                ],
            }
        ]
    )
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["tasks", "list", "--label", "work"])

    assert result.exit_code == 0
    assert [task["id"] for task in json.loads(result.stdout)] == ["1"]
