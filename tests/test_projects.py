from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_projects_list_returns_sorted_json(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [
                    {"id": "2", "name": "Zeta", "is_inbox_project": False, "parent_id": None},
                    {"id": "1", "name": "Alpha", "is_inbox_project": True, "parent_id": None},
                ]
            }
        ]
    )
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["projects", "list"])

    assert result.exit_code == 0
    assert [project["name"] for project in json.loads(result.stdout)] == ["Alpha", "Zeta"]


def test_projects_get_resolves_exact_name(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {"projects": [{"id": "p1", "name": "Inbox"}, {"id": "p2", "name": "Tobber"}]},
        ]
    )
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["projects", "get", "Tobber"])

    assert result.exit_code == 0
    assert json.loads(result.stdout)["id"] == "p2"
