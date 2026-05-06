"""Lightweight Todoist data models and output shaping."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

JsonDict = dict[str, Any]


@dataclass(slots=True)
class SyncSnapshot:
    projects: list[JsonDict] = field(default_factory=list)
    sections: list[JsonDict] = field(default_factory=list)
    tasks: list[JsonDict] = field(default_factory=list)
    labels: list[JsonDict] = field(default_factory=list)
    user: JsonDict | None = None

    @classmethod
    def from_sync_payload(cls, payload: JsonDict) -> SyncSnapshot:
        return cls(
            projects=list(payload.get("projects") or []),
            sections=list(payload.get("sections") or []),
            tasks=list(payload.get("items") or []),
            labels=list(payload.get("labels") or []),
            user=payload.get("user"),
        )


def shape_project(project: JsonDict) -> JsonDict:
    return {
        "id": project.get("id"),
        "name": project.get("name"),
        "is_inbox_project": project.get("is_inbox_project"),
        "parent_id": project.get("parent_id"),
        "is_deleted": project.get("is_deleted", False),
    }


def shape_section(section: JsonDict) -> JsonDict:
    return {
        "id": section.get("id"),
        "name": section.get("name"),
        "project_id": section.get("project_id"),
        "is_deleted": section.get("is_deleted", False),
    }


def shape_task(task: JsonDict) -> JsonDict:
    return {
        "id": task.get("id"),
        "content": task.get("content"),
        "description": task.get("description"),
        "project_id": task.get("project_id"),
        "section_id": task.get("section_id"),
        "parent_id": task.get("parent_id"),
        "labels": list(task.get("labels") or []),
        "priority": task.get("priority"),
        "due": task.get("due"),
        "deadline": task.get("deadline"),
        "added_at": task.get("added_at"),
        "updated_at": task.get("updated_at"),
        "completed_at": task.get("completed_at"),
        "child_order": task.get("child_order"),
        "checked": task.get("checked", False),
        "is_deleted": task.get("is_deleted", False),
    }
