from __future__ import annotations

import pytest

from todoist_agent_cli.errors import LookupFailure
from todoist_agent_cli.resolvers import resolve_project, resolve_section


def test_resolve_project_by_exact_name():
    project = resolve_project(
        [
            {"id": "1", "name": "Inbox"},
            {"id": "2", "name": "Tobber"},
        ],
        "Tobber",
    )
    assert project["id"] == "2"


def test_resolve_project_rejects_ambiguous_exact_names():
    with pytest.raises(LookupFailure, match="Ambiguous project lookup"):
        resolve_project(
            [
                {"id": "1", "name": "Tobber"},
                {"id": "2", "name": "Tobber"},
            ],
            "Tobber",
        )


def test_resolve_section_scopes_to_project():
    section = resolve_section(
        [
            {"id": "10", "name": "Today", "project_id": "1"},
            {"id": "11", "name": "Today", "project_id": "2"},
        ],
        "Today",
        "2",
    )
    assert section["id"] == "11"

