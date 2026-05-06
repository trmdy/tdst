"""Strict object resolution helpers."""

from __future__ import annotations

from collections.abc import Iterable

from todoist_agent_cli.errors import LookupFailure
from todoist_agent_cli.models import JsonDict


def resolve_project(projects: Iterable[JsonDict], ref: str) -> JsonDict:
    active_projects = [project for project in projects if not project.get("is_deleted", False)]
    id_match = next((project for project in active_projects if str(project.get("id")) == ref), None)
    if id_match:
        return id_match

    matches = [project for project in active_projects if project.get("name") == ref]
    return _one_or_error(matches, "project", ref)


def resolve_section(
    sections: Iterable[JsonDict], ref: str, project_id: str | None = None
) -> JsonDict:
    active_sections = [section for section in sections if not section.get("is_deleted", False)]
    candidates = [
        section
        for section in active_sections
        if project_id is None or str(section.get("project_id")) == str(project_id)
    ]
    id_match = next((section for section in candidates if str(section.get("id")) == ref), None)
    if id_match:
        return id_match

    matches = [section for section in candidates if section.get("name") == ref]
    return _one_or_error(matches, "section", ref)


def resolve_task(
    tasks: Iterable[JsonDict], task_id: str, *, allow_deleted: bool = False
) -> JsonDict:
    for task in tasks:
        if str(task.get("id")) != task_id:
            continue
        if task.get("is_deleted", False) and not allow_deleted:
            break
        return task
    raise LookupFailure(f'No task found for "{task_id}".')


def _one_or_error(matches: list[JsonDict], kind: str, ref: str) -> JsonDict:
    if not matches:
        raise LookupFailure(f'No {kind} found for "{ref}".')
    if len(matches) > 1:
        raise LookupFailure(f'Ambiguous {kind} lookup for "{ref}". Use an ID instead.')
    return matches[0]
