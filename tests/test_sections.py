from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.main import app


def test_sections_list_filters_to_project(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[
            {
                "projects": [{"id": "p1", "name": "Tobber"}],
                "sections": [
                    {"id": "s1", "name": "Today", "project_id": "p1"},
                    {"id": "s2", "name": "Later", "project_id": "p2"},
                ],
            }
        ]
    )
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["sections", "list", "--project", "Tobber"])

    assert result.exit_code == 0
    assert json.loads(result.stdout) == [
        {"id": "s1", "is_deleted": False, "name": "Today", "project_id": "p1"}
    ]
