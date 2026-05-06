"""Section service."""

from __future__ import annotations

from todoist_agent_cli.infra.todoist_client import TodoistClient
from todoist_agent_cli.models import SyncSnapshot, shape_section
from todoist_agent_cli.resolvers import resolve_project, resolve_section


class SectionsService:
    def __init__(self, client: TodoistClient) -> None:
        self._client = client

    def list_sections(self, project_ref: str) -> list[dict[str, object]]:
        snapshot = SyncSnapshot.from_sync_payload(self._client.sync_read(["projects", "sections"]))
        project = resolve_project(snapshot.projects, project_ref)
        sections = [
            section
            for section in snapshot.sections
            if not section.get("is_deleted", False)
            and str(section.get("project_id")) == str(project.get("id"))
        ]
        return [shape_section(section) for section in sorted(sections, key=_section_sort_key)]

    def get_section(self, section_ref: str) -> dict[str, object]:
        snapshot = SyncSnapshot.from_sync_payload(self._client.sync_read(["sections"]))
        return shape_section(resolve_section(snapshot.sections, section_ref))


def _section_sort_key(section: dict[str, object]) -> tuple[str, str]:
    return (str(section.get("name") or ""), str(section.get("id") or ""))

