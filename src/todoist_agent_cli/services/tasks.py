"""Task service."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from todoist_agent_cli.errors import RemoteError, SafetyError, ValidationError
from todoist_agent_cli.infra.sync_commands import (
    BuiltCommand,
    build_add_task,
    build_close_task,
    build_delete_task,
    build_move_task,
    build_update_task,
)
from todoist_agent_cli.infra.todoist_client import TodoistClient
from todoist_agent_cli.models import JsonDict, SyncSnapshot, shape_task
from todoist_agent_cli.resolvers import resolve_project, resolve_section, resolve_task

BATCH_FORCE_THRESHOLD = 20


@dataclass(slots=True)
class TaskUpdateRequest:
    content: str | None = None
    description: str | None = None
    labels: list[str] | None = None
    priority: int | None = None
    due: str | None = None
    clear_due: bool = False
    deadline: str | None = None
    clear_deadline: bool = False
    project: str | None = None
    section: str | None = None


class TasksService:
    def __init__(self, client: TodoistClient) -> None:
        self._client = client

    def list_tasks(
        self,
        *,
        project: str | None = None,
        section: str | None = None,
        label: str | None = None,
        priority: int | None = None,
        due_today: bool = False,
        overdue: bool = False,
        include_all: bool = False,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        snapshot = self._read_snapshot(include_user=False)
        tasks = self._select_tasks(
            snapshot,
            project=project,
            section=section,
            label=label,
            priority=priority,
            due_today=due_today,
            overdue=overdue,
            include_all=include_all,
        )
        shaped = [shape_task(task) for task in tasks]
        if limit is not None:
            shaped = shaped[:limit]
        return shaped

    def get_task(self, task_id: str) -> dict[str, Any]:
        snapshot = self._read_snapshot(include_user=False)
        return shape_task(resolve_task(snapshot.tasks, task_id))

    def add_task(
        self,
        *,
        content: str,
        project: str | None = None,
        section: str | None = None,
        description: str | None = None,
        labels: list[str] | None = None,
        priority: int | None = None,
        due: str | None = None,
        deadline: str | None = None,
    ) -> dict[str, Any]:
        snapshot = self._read_snapshot(include_user=False)
        args: JsonDict = {"content": content}
        target_project_id = None
        if project is not None:
            target_project = resolve_project(snapshot.projects, project)
            target_project_id = str(target_project["id"])
            args["project_id"] = target_project_id
        if section is not None:
            target_section = resolve_section(snapshot.sections, section, target_project_id)
            args["section_id"] = target_section["id"]
            if target_project_id is None:
                args["project_id"] = target_section["project_id"]
        if description is not None:
            args["description"] = description
        if labels:
            args["labels"] = labels
        if priority is not None:
            _validate_priority(priority)
            args["priority"] = priority
        if due is not None:
            args["due"] = _build_due_payload(due)
        if deadline is not None:
            args["deadline"] = _build_deadline_payload(deadline)

        command = build_add_task(args)
        response = self._client.sync_write([command.command])
        _require_command_ok(command, response)
        created_task_id = (response.get("temp_id_mapping") or {}).get(command.temp_id)
        if not created_task_id:
            raise RemoteError("Todoist did not return a task ID for the new task.")
        snapshot = self._read_snapshot(include_user=False)
        return shape_task(resolve_task(snapshot.tasks, str(created_task_id)))

    def update_task(self, task_id: str, request: TaskUpdateRequest) -> dict[str, Any]:
        snapshot = self._read_snapshot(include_user=False)
        existing = resolve_task(snapshot.tasks, task_id)
        commands: list[BuiltCommand] = []

        update_args: JsonDict = {}
        if request.content is not None:
            update_args["content"] = request.content
        if request.description is not None:
            update_args["description"] = request.description
        if request.labels is not None:
            update_args["labels"] = request.labels
        if request.priority is not None:
            _validate_priority(request.priority)
            update_args["priority"] = request.priority
        if request.clear_due:
            update_args["due"] = None
        elif request.due is not None:
            update_args["due"] = _build_due_payload(request.due)
        if request.clear_deadline:
            update_args["deadline"] = None
        elif request.deadline is not None:
            update_args["deadline"] = _build_deadline_payload(request.deadline)
        if update_args:
            commands.append(build_update_task(task_id, update_args))

        move_args = self._resolve_move_args(
            snapshot,
            current_task=existing,
            project_ref=request.project,
            section_ref=request.section,
        )
        if move_args:
            commands.append(build_move_task(task_id, move_args))

        if not commands:
            raise ValidationError("No updates requested.")

        response = self._client.sync_write([command.command for command in commands])
        for command in commands:
            _require_command_ok(command, response)

        snapshot = self._read_snapshot(include_user=False)
        return shape_task(resolve_task(snapshot.tasks, task_id))

    def reprioritize_tasks(
        self,
        updates: list[tuple[str, int]],
        *,
        force: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if not updates:
            raise ValidationError("reprioritize requires at least one task priority update.")

        snapshot = self._read_snapshot(include_user=False)
        tasks_and_priorities = []
        for task_id, priority in updates:
            _validate_priority(priority)
            task = resolve_task(snapshot.tasks, task_id)
            tasks_and_priorities.append((task, priority))

        self._ensure_batch_allowed("reprioritize", len(tasks_and_priorities), force)
        if dry_run:
            return {
                "action": "reprioritize",
                "dry_run": True,
                "results": [
                    {
                        "task_id": str(task["id"]),
                        "content": task.get("content"),
                        "ok": True,
                        "dry_run": True,
                        "before_priority": task.get("priority"),
                        "after_priority": priority,
                    }
                    for task, priority in tasks_and_priorities
                ],
            }

        commands = [
            build_update_task(str(task["id"]), {"priority": priority})
            for task, priority in tasks_and_priorities
        ]
        response = self._client.sync_write([command.command for command in commands])
        return {"results": _build_batch_results(commands, response)}

    def complete_tasks(
        self,
        task_ids: list[str],
        *,
        force: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        snapshot = self._read_snapshot(include_user=False)
        tasks = [resolve_task(snapshot.tasks, task_id) for task_id in task_ids]
        self._ensure_batch_allowed("complete", len(tasks), force)
        if dry_run:
            return _build_dry_run_results("complete", tasks)
        commands = [build_close_task(str(task["id"])) for task in tasks]
        response = self._client.sync_write([command.command for command in commands])
        return {"results": _build_batch_results(commands, response)}

    def delete_tasks(
        self,
        task_ids: list[str],
        *,
        confirm: bool,
        force: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if not confirm:
            raise SafetyError("Delete is blocked. Re-run with --yes.")
        snapshot = self._read_snapshot(include_user=False)
        tasks = [resolve_task(snapshot.tasks, task_id) for task_id in task_ids]
        self._ensure_batch_allowed("delete", len(tasks), force)
        if dry_run:
            return _build_dry_run_results("delete", tasks)
        commands = [build_delete_task(str(task["id"])) for task in tasks]
        response = self._client.sync_write([command.command for command in commands])
        return {"results": _build_batch_results(commands, response)}

    def move_tasks(
        self,
        task_ids: list[str],
        *,
        project: str | None,
        section: str | None,
        force: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if project is None and section is None:
            raise ValidationError("Move requires --project or --section.")
        snapshot = self._read_snapshot(include_user=False)
        tasks = [resolve_task(snapshot.tasks, task_id) for task_id in task_ids]
        self._ensure_batch_allowed("move", len(tasks), force)
        if dry_run:
            preview_results = []
            for task in tasks:
                preview_results.append(
                    {
                        "task_id": str(task["id"]),
                        "content": task.get("content"),
                        "ok": True,
                        "dry_run": True,
                        "target": self._resolve_move_args(
                            snapshot,
                            current_task=task,
                            project_ref=project,
                            section_ref=section,
                        ),
                    }
                )
            return {"action": "move", "dry_run": True, "results": preview_results}
        commands: list[BuiltCommand] = []
        for task in tasks:
            commands.append(
                build_move_task(
                    str(task["id"]),
                    self._resolve_move_args(
                        snapshot,
                        current_task=task,
                        project_ref=project,
                        section_ref=section,
                    ),
                )
            )
        response = self._client.sync_write([command.command for command in commands])
        return {"results": _build_batch_results(commands, response)}

    def relabel_tasks(
        self,
        task_ids: list[str],
        *,
        add_labels: list[str] | None = None,
        remove_labels: list[str] | None = None,
        clear: bool = False,
        force: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if not add_labels and not remove_labels and not clear:
            raise ValidationError("Relabel requires --add-label, --remove-label, or --clear.")

        snapshot = self._read_snapshot(include_user=False)
        tasks = [resolve_task(snapshot.tasks, task_id) for task_id in task_ids]
        self._ensure_batch_allowed("relabel", len(tasks), force)

        changes = []
        for task in tasks:
            existing_labels = list(task.get("labels") or [])
            next_labels = [] if clear else existing_labels.copy()
            next_labels = [label for label in next_labels if label not in (remove_labels or [])]
            for label in add_labels or []:
                if label not in next_labels:
                    next_labels.append(label)
            changes.append((task, existing_labels, next_labels))

        if dry_run:
            return {
                "action": "relabel",
                "dry_run": True,
                "results": [
                    {
                        "task_id": str(task["id"]),
                        "content": task.get("content"),
                        "ok": True,
                        "dry_run": True,
                        "before_labels": before,
                        "after_labels": after,
                    }
                    for task, before, after in changes
                ],
            }

        commands = [
            build_update_task(str(task["id"]), {"labels": after})
            for task, _before, after in changes
        ]
        response = self._client.sync_write([command.command for command in commands])
        return {"results": _build_batch_results(commands, response)}

    def close_batch(
        self,
        *,
        project: str | None = None,
        section: str | None = None,
        label: str | None = None,
        priority: int | None = None,
        due_today: bool = False,
        overdue: bool = False,
        include_all: bool = False,
        limit: int | None = None,
        all_open: bool = False,
        confirm: bool = False,
        force: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if not all_open and not any([project, section, label, priority, due_today, overdue, limit]):
            raise ValidationError("close-batch requires a filter or --all-open.")
        if not dry_run and not confirm:
            raise SafetyError(
                "close-batch is blocked. Re-run with --yes or preview with --dry-run."
            )

        snapshot = self._read_snapshot(include_user=False)
        tasks = self._select_tasks(
            snapshot,
            project=project,
            section=section,
            label=label,
            priority=priority,
            due_today=due_today,
            overdue=overdue,
            include_all=include_all,
        )
        if limit is not None:
            tasks = tasks[:limit]

        self._ensure_batch_allowed("close-batch", len(tasks), force)
        if dry_run:
            return _build_dry_run_results("close-batch", tasks)

        commands = [build_close_task(str(task["id"])) for task in tasks]
        response = self._client.sync_write([command.command for command in commands])
        return {"results": _build_batch_results(commands, response)}

    def _read_snapshot(self, *, include_user: bool) -> SyncSnapshot:
        resource_types = ["projects", "sections", "items"]
        if include_user:
            resource_types.append("user")
        return SyncSnapshot.from_sync_payload(self._client.sync_read(resource_types))

    def _resolve_move_args(
        self,
        snapshot: SyncSnapshot,
        *,
        current_task: JsonDict,
        project_ref: str | None,
        section_ref: str | None,
    ) -> JsonDict:
        if project_ref is None and section_ref is None:
            return {}

        project_id = str(current_task.get("project_id") or "")
        if project_ref is not None:
            project_id = str(resolve_project(snapshot.projects, project_ref)["id"])

        if section_ref is not None:
            section = resolve_section(snapshot.sections, section_ref, project_id)
            return {"section_id": section["id"]}

        return {"project_id": project_id}

    def _select_tasks(
        self,
        snapshot: SyncSnapshot,
        *,
        project: str | None = None,
        section: str | None = None,
        label: str | None = None,
        priority: int | None = None,
        due_today: bool = False,
        overdue: bool = False,
        include_all: bool = False,
    ) -> list[JsonDict]:
        project_id = resolve_project(snapshot.projects, project)["id"] if project else None
        section_id = None
        if section:
            section_obj = resolve_section(
                snapshot.sections,
                section,
                str(project_id) if project_id is not None else None,
            )
            section_id = section_obj["id"]

        tasks = []
        for task in snapshot.tasks:
            if not include_all and _is_closed_or_deleted(task):
                continue
            if project_id is not None and str(task.get("project_id")) != str(project_id):
                continue
            if section_id is not None and str(task.get("section_id")) != str(section_id):
                continue
            if label is not None and label not in (task.get("labels") or []):
                continue
            if priority is not None and int(task.get("priority") or 0) != priority:
                continue
            if due_today and not _is_due_today(task):
                continue
            if overdue and not _is_overdue(task):
                continue
            tasks.append(task)

        tasks.sort(key=_task_sort_key)
        return tasks

    def _ensure_batch_allowed(self, action: str, count: int, force: bool) -> None:
        if count > BATCH_FORCE_THRESHOLD and not force:
            raise SafetyError(
                f'{action} matches {count} tasks. Re-run with --force to operate on more than '
                f"{BATCH_FORCE_THRESHOLD} tasks."
            )


def _build_due_payload(value: str) -> dict[str, str]:
    return {"string": value}


def _build_deadline_payload(value: str) -> dict[str, str]:
    return {"date": value}


def _validate_priority(priority: int) -> None:
    if priority < 1 or priority > 4:
        raise ValidationError("Priority must be between 1 and 4.")


def _task_sort_key(task: JsonDict) -> tuple[int, str, str]:
    child_order = int(task.get("child_order") or 0)
    added_at = str(task.get("added_at") or "")
    task_id = str(task.get("id") or "")
    return (child_order, added_at, task_id)


def _is_closed_or_deleted(task: JsonDict) -> bool:
    return bool(task.get("checked") or task.get("is_deleted") or task.get("completed_at"))


def _is_due_today(task: JsonDict) -> bool:
    due = task.get("due") or {}
    due_value = str(due.get("date") or due.get("datetime") or "")
    return due_value[:10] == date.today().isoformat()


def _is_overdue(task: JsonDict) -> bool:
    due = task.get("due") or {}
    due_value = str(due.get("date") or due.get("datetime") or "")
    if len(due_value) < 10:
        return False
    return due_value[:10] < date.today().isoformat()


def _build_batch_results(commands: list[BuiltCommand], response: JsonDict) -> list[JsonDict]:
    sync_status = response.get("sync_status") or {}
    results: list[JsonDict] = []
    for command in commands:
        raw_status = sync_status.get(command.uuid, {"error": "missing sync status"})
        ok = raw_status == "ok"
        result: JsonDict = {
            "task_id": command.reference_id,
            "ok": ok,
        }
        if not ok:
            result["error"] = raw_status
        results.append(result)
    return results


def _build_dry_run_results(action: str, tasks: list[JsonDict]) -> JsonDict:
    return {
        "action": action,
        "dry_run": True,
        "results": [
            {
                "task_id": str(task.get("id")),
                "content": task.get("content"),
                "ok": True,
                "dry_run": True,
            }
            for task in tasks
        ],
    }


def _require_command_ok(command: BuiltCommand, response: JsonDict) -> None:
    sync_status = response.get("sync_status") or {}
    status = sync_status.get(command.uuid)
    if status == "ok":
        return
    raise RemoteError(f"Todoist rejected command {command.command['type']}: {status!r}")
