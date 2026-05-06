"""Project service."""

from __future__ import annotations

from todoist_agent_cli.infra.todoist_client import TodoistClient
from todoist_agent_cli.models import SyncSnapshot, shape_project
from todoist_agent_cli.resolvers import resolve_project


class ProjectsService:
    def __init__(self, client: TodoistClient) -> None:
        self._client = client

    def list_projects(self, *, name: str | None = None) -> list[dict[str, object]]:
        snapshot = SyncSnapshot.from_sync_payload(self._client.sync_read(["projects"]))
        projects = [
            project for project in snapshot.projects if not project.get("is_deleted", False)
        ]
        if name is not None:
            projects = [project for project in projects if project.get("name") == name]
        return [shape_project(project) for project in sorted(projects, key=_project_sort_key)]

    def get_project(self, ref: str) -> dict[str, object]:
        snapshot = SyncSnapshot.from_sync_payload(self._client.sync_read(["projects"]))
        return shape_project(resolve_project(snapshot.projects, ref))


def _project_sort_key(project: dict[str, object]) -> tuple[str, str]:
    return (str(project.get("name") or ""), str(project.get("id") or ""))
