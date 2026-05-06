"""Typer entrypoint for the Todoist CLI."""

from __future__ import annotations

import json
import sys
from typing import Annotated

import typer

from todoist_agent_cli.config import Config
from todoist_agent_cli.errors import CliError
from todoist_agent_cli.infra.todoist_client import build_client
from todoist_agent_cli.output import OutputFormat, emit_error, emit_success
from todoist_agent_cli.services.projects import ProjectsService
from todoist_agent_cli.services.sections import SectionsService
from todoist_agent_cli.services.tasks import TasksService, TaskUpdateRequest

app = typer.Typer(help="Agent-first Todoist CLI.")
projects_app = typer.Typer(help="Project commands.", no_args_is_help=True)
sections_app = typer.Typer(help="Section commands.", no_args_is_help=True)
tasks_app = typer.Typer(help="Task commands.", no_args_is_help=True)

app.add_typer(projects_app, name="projects")
app.add_typer(sections_app, name="sections")
app.add_typer(tasks_app, name="tasks")

OutputOption = Annotated[
    OutputFormat,
    typer.Option("--format", help="Output format.", case_sensitive=False),
]
TaskIdsArgument = Annotated[
    list[str] | None,
    typer.Argument(
        help="Task IDs. Can also be provided via --task-id or --stdin.",
        show_default=False,
    ),
]


def run_with_client(callback, output_format: OutputFormat) -> None:
    try:
        with build_client() as client:
            emit_success(callback(client), output_format)
    except CliError as exc:
        emit_error(exc.message)
        raise typer.Exit(code=exc.exit_code) from exc


def collect_task_ids(
    task_ids: list[str] | None,
    option_task_ids: list[str] | None,
    read_stdin: bool,
) -> list[str]:
    merged: list[str] = []
    merged.extend(task_ids or [])
    merged.extend(option_task_ids or [])
    if read_stdin:
        merged.extend(parse_task_ids_from_stdin())

    merged = list(dict.fromkeys(merged))
    if not merged:
        raise typer.BadParameter("No task IDs provided.")
    return merged


def parse_task_ids_from_stdin() -> list[str]:
    raw = sys.stdin.read().strip()
    if not raw:
        raise typer.BadParameter("Expected task IDs on stdin.")

    try:
        payload = json.loads(raw)
    except ValueError:
        return [line.strip() for line in raw.splitlines() if line.strip()]

    if isinstance(payload, str):
        return [payload]
    if isinstance(payload, list):
        return [str(item["id"]) if isinstance(item, dict) else str(item) for item in payload]
    if isinstance(payload, dict):
        if "task_ids" in payload and isinstance(payload["task_ids"], list):
            return [str(item) for item in payload["task_ids"]]
        if "tasks" in payload and isinstance(payload["tasks"], list):
            return [
                str(item["id"])
                for item in payload["tasks"]
                if isinstance(item, dict) and "id" in item
            ]

    raise typer.BadParameter(
        'Unsupported stdin payload. Use lines, a JSON array, or {"task_ids": [...]} .'
    )


def collect_priority_updates(
    updates: list[str] | None,
    option_updates: list[str] | None,
    read_stdin: bool,
) -> list[tuple[str, int]]:
    collected: list[tuple[str, int]] = []
    for token in updates or []:
        collected.append(parse_priority_update(token))
    for token in option_updates or []:
        collected.append(parse_priority_update(token))
    if read_stdin:
        collected.extend(parse_priority_updates_from_stdin())
    if not collected:
        raise typer.BadParameter("No priority updates provided.")
    return collected


def parse_priority_updates_from_stdin() -> list[tuple[str, int]]:
    raw = sys.stdin.read().strip()
    if not raw:
        raise typer.BadParameter("Expected priority updates on stdin.")

    try:
        payload = json.loads(raw)
    except ValueError:
        return [parse_priority_update(line.strip()) for line in raw.splitlines() if line.strip()]

    if isinstance(payload, dict):
        if "updates" in payload:
            return parse_priority_updates_payload(payload["updates"])
        if "tasks" in payload:
            return parse_priority_updates_payload(payload["tasks"])
        return [
            (str(task_id), parse_priority_value(priority))
            for task_id, priority in payload.items()
        ]

    return parse_priority_updates_payload(payload)


def parse_priority_updates_payload(payload: object) -> list[tuple[str, int]]:
    if isinstance(payload, str):
        return [parse_priority_update(payload)]
    if not isinstance(payload, list):
        raise typer.BadParameter(
            'Unsupported stdin payload. Use lines, "task_id=priority", '
            'a JSON object, or {"updates": [{"id": "...", "priority": 3}]} .'
        )

    parsed: list[tuple[str, int]] = []
    for item in payload:
        if isinstance(item, str):
            parsed.append(parse_priority_update(item))
            continue
        if isinstance(item, dict) and "id" in item and "priority" in item:
            parsed.append((str(item["id"]), parse_priority_value(item["priority"])))
            continue
        raise typer.BadParameter("Each priority update must be a string or an id/priority object.")
    return parsed


def parse_priority_update(token: str) -> tuple[str, int]:
    separator = "=" if "=" in token else ":"
    if separator not in token:
        raise typer.BadParameter("Priority updates must use task_id=priority.")
    task_id, priority = token.split(separator, 1)
    task_id = task_id.strip()
    if not task_id:
        raise typer.BadParameter("Priority update is missing a task ID.")
    return task_id, parse_priority_value(priority)


def parse_priority_value(value: object) -> int:
    try:
        priority = int(str(value).strip())
    except ValueError as exc:
        raise typer.BadParameter("Priority must be an integer between 1 and 4.") from exc
    if priority < 1 or priority > 4:
        raise typer.BadParameter("Priority must be an integer between 1 and 4.")
    return priority


@app.callback(invoke_without_command=True)
def root(ctx: typer.Context) -> None:
    """Bootstrap config on bare invocation, then show help."""

    if ctx.invoked_subcommand is not None:
        return

    try:
        Config.load()
    except CliError as exc:
        emit_error(exc.message)
        raise typer.Exit(code=exc.exit_code) from exc

    typer.echo(ctx.get_help())
    raise typer.Exit()


@app.command()
def doctor(
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Check auth and connectivity."""

    def _doctor(client):
        payload = client.sync_read(["user"])
        user = payload.get("user") or {}
        return {
            "ok": True,
            "user": {
                "id": user.get("id"),
                "email": user.get("email"),
                "full_name": user.get("full_name"),
            },
        }

    run_with_client(_doctor, output_format)


@projects_app.command("list")
def projects_list(
    name: Annotated[str | None, typer.Option("--name", help="Filter by exact name.")] = None,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """List projects."""

    run_with_client(lambda client: ProjectsService(client).list_projects(name=name), output_format)


@projects_app.command("get")
def projects_get(
    project_ref: Annotated[str, typer.Argument(help="Project ID or exact name.")],
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Get one project."""

    run_with_client(lambda client: ProjectsService(client).get_project(project_ref), output_format)


@sections_app.command("list")
def sections_list(
    project: Annotated[str, typer.Option("--project", help="Project ID or exact name.")],
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """List sections for a project."""

    run_with_client(lambda client: SectionsService(client).list_sections(project), output_format)


@sections_app.command("get")
def sections_get(
    section_ref: Annotated[str, typer.Argument(help="Section ID or exact name.")],
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Get one section."""

    run_with_client(lambda client: SectionsService(client).get_section(section_ref), output_format)


@tasks_app.command("list")
def tasks_list(
    project: Annotated[
        str | None, typer.Option("--project", help="Project ID or exact name.")
    ] = None,
    section: Annotated[
        str | None, typer.Option("--section", help="Section ID or exact name.")
    ] = None,
    label: Annotated[str | None, typer.Option("--label", help="Exact label name.")] = None,
    priority: Annotated[int | None, typer.Option("--priority", min=1, max=4)] = None,
    due_today: Annotated[bool, typer.Option("--due-today", help="Only tasks due today.")] = False,
    overdue: Annotated[bool, typer.Option("--overdue", help="Only overdue tasks.")] = False,
    include_all: Annotated[
        bool, typer.Option("--all", help="Include completed/deleted tasks.")
    ] = False,
    limit: Annotated[int | None, typer.Option("--limit", min=1)] = None,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """List tasks."""

    def _list(client):
        service = TasksService(client)
        return service.list_tasks(
            project=project,
            section=section,
            label=label,
            priority=priority,
            due_today=due_today,
            overdue=overdue,
            include_all=include_all,
            limit=limit,
        )

    run_with_client(_list, output_format)


@tasks_app.command("get")
def tasks_get(
    task_id: Annotated[str, typer.Argument(help="Task ID.")],
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Get one task."""

    run_with_client(lambda client: TasksService(client).get_task(task_id), output_format)


@tasks_app.command("add")
def tasks_add(
    content: Annotated[str, typer.Argument(help="Task content.")],
    project: Annotated[
        str | None, typer.Option("--project", help="Project ID or exact name.")
    ] = None,
    section: Annotated[
        str | None, typer.Option("--section", help="Section ID or exact name.")
    ] = None,
    description: Annotated[str | None, typer.Option("--description")] = None,
    labels: Annotated[
        list[str] | None, typer.Option("--label", help="Repeat to add multiple labels.")
    ] = None,
    priority: Annotated[int | None, typer.Option("--priority", min=1, max=4)] = None,
    due: Annotated[str | None, typer.Option("--due", help="Human or absolute due date.")] = None,
    deadline: Annotated[
        str | None, typer.Option("--deadline", help="Deadline date YYYY-MM-DD.")
    ] = None,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Create a task."""

    def _add(client):
        service = TasksService(client)
        return service.add_task(
            content=content,
            project=project,
            section=section,
            description=description,
            labels=labels,
            priority=priority,
            due=due,
            deadline=deadline,
        )

    run_with_client(_add, output_format)


@tasks_app.command("update")
def tasks_update(
    task_id: Annotated[str, typer.Argument(help="Task ID.")],
    content: Annotated[str | None, typer.Option("--content")] = None,
    description: Annotated[str | None, typer.Option("--description")] = None,
    labels: Annotated[
        list[str] | None,
        typer.Option("--label", help="Replace labels with the repeated values."),
    ] = None,
    clear_labels: Annotated[
        bool, typer.Option("--clear-labels", help="Remove all labels.")
    ] = False,
    priority: Annotated[int | None, typer.Option("--priority", min=1, max=4)] = None,
    due: Annotated[str | None, typer.Option("--due")] = None,
    clear_due: Annotated[bool, typer.Option("--clear-due")] = False,
    deadline: Annotated[str | None, typer.Option("--deadline")] = None,
    clear_deadline: Annotated[bool, typer.Option("--clear-deadline")] = False,
    project: Annotated[str | None, typer.Option("--project")] = None,
    section: Annotated[str | None, typer.Option("--section")] = None,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Update a task."""

    if clear_labels and labels:
        raise typer.BadParameter("Use either --label or --clear-labels.")
    if clear_due and due:
        raise typer.BadParameter("Use either --due or --clear-due.")
    if clear_deadline and deadline:
        raise typer.BadParameter("Use either --deadline or --clear-deadline.")

    request = TaskUpdateRequest(
        content=content,
        description=description,
        labels=[] if clear_labels else labels,
        priority=priority,
        due=due,
        clear_due=clear_due,
        deadline=deadline,
        clear_deadline=clear_deadline,
        project=project,
        section=section,
    )
    run_with_client(
        lambda client: TasksService(client).update_task(task_id, request),
        output_format,
    )


@tasks_app.command("reprioritize")
def tasks_reprioritize(
    updates: Annotated[
        list[str] | None,
        typer.Argument(
            help="Priority updates as task_id=priority. Can also use --update or --stdin.",
            show_default=False,
        ),
    ] = None,
    option_updates: Annotated[
        list[str] | None,
        typer.Option("--update", help="Repeat priority updates as task_id=priority."),
    ] = None,
    read_stdin: Annotated[
        bool,
        typer.Option(
            "--stdin",
            help="Read updates from lines, JSON object, or JSON id/priority objects.",
        ),
    ] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force", help="Allow batches larger than the default safety threshold."
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview affected tasks without changing Todoist."),
    ] = False,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Update many task priorities in one Todoist sync write."""

    parsed_updates = collect_priority_updates(updates, option_updates, read_stdin)
    run_with_client(
        lambda client: TasksService(client).reprioritize_tasks(
            parsed_updates,
            force=force,
            dry_run=dry_run,
        ),
        output_format,
    )


@tasks_app.command("complete")
def tasks_complete(
    task_ids: TaskIdsArgument = None,
    option_task_ids: Annotated[
        list[str] | None,
        typer.Option("--task-id", help="Repeat to pass task IDs explicitly."),
    ] = None,
    read_stdin: Annotated[bool, typer.Option("--stdin", help="Read task IDs from stdin.")] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force", help="Allow batches larger than the default safety threshold."
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview affected tasks without changing Todoist."),
    ] = False,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Complete tasks."""

    resolved_task_ids = collect_task_ids(task_ids, option_task_ids, read_stdin)
    run_with_client(
        lambda client: TasksService(client).complete_tasks(
            resolved_task_ids,
            force=force,
            dry_run=dry_run,
        ),
        output_format,
    )


@tasks_app.command("delete")
def tasks_delete(
    task_ids: TaskIdsArgument = None,
    option_task_ids: Annotated[
        list[str] | None,
        typer.Option("--task-id", help="Repeat to pass task IDs explicitly."),
    ] = None,
    read_stdin: Annotated[bool, typer.Option("--stdin", help="Read task IDs from stdin.")] = False,
    yes: Annotated[bool, typer.Option("--yes", help="Confirm delete.")] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force", help="Allow batches larger than the default safety threshold."
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview affected tasks without changing Todoist."),
    ] = False,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Delete tasks."""

    resolved_task_ids = collect_task_ids(task_ids, option_task_ids, read_stdin)
    run_with_client(
        lambda client: TasksService(client).delete_tasks(
            resolved_task_ids,
            confirm=yes,
            force=force,
            dry_run=dry_run,
        ),
        output_format,
    )


@tasks_app.command("move")
def tasks_move(
    task_ids: TaskIdsArgument = None,
    option_task_ids: Annotated[
        list[str] | None,
        typer.Option("--task-id", help="Repeat to pass task IDs explicitly."),
    ] = None,
    read_stdin: Annotated[bool, typer.Option("--stdin", help="Read task IDs from stdin.")] = False,
    project: Annotated[str | None, typer.Option("--project")] = None,
    section: Annotated[str | None, typer.Option("--section")] = None,
    force: Annotated[
        bool,
        typer.Option(
            "--force", help="Allow batches larger than the default safety threshold."
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview affected tasks without changing Todoist."),
    ] = False,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Move tasks."""

    resolved_task_ids = collect_task_ids(task_ids, option_task_ids, read_stdin)
    run_with_client(
        lambda client: TasksService(client).move_tasks(
            resolved_task_ids,
            project=project,
            section=section,
            force=force,
            dry_run=dry_run,
        ),
        output_format,
    )


@tasks_app.command("relabel")
def tasks_relabel(
    task_ids: TaskIdsArgument = None,
    option_task_ids: Annotated[
        list[str] | None,
        typer.Option("--task-id", help="Repeat to pass task IDs explicitly."),
    ] = None,
    read_stdin: Annotated[bool, typer.Option("--stdin", help="Read task IDs from stdin.")] = False,
    add_labels: Annotated[
        list[str] | None,
        typer.Option("--add-label", help="Repeat to add one or more labels."),
    ] = None,
    remove_labels: Annotated[
        list[str] | None,
        typer.Option("--remove-label", help="Repeat to remove one or more labels."),
    ] = None,
    clear: Annotated[
        bool,
        typer.Option("--clear", help="Remove all labels before applying additions."),
    ] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force", help="Allow batches larger than the default safety threshold."
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview affected tasks without changing Todoist."),
    ] = False,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Add, remove, or clear labels on multiple tasks."""

    resolved_task_ids = collect_task_ids(task_ids, option_task_ids, read_stdin)
    run_with_client(
        lambda client: TasksService(client).relabel_tasks(
            resolved_task_ids,
            add_labels=add_labels,
            remove_labels=remove_labels,
            clear=clear,
            force=force,
            dry_run=dry_run,
        ),
        output_format,
    )


@tasks_app.command("close-batch")
def tasks_close_batch(
    project: Annotated[
        str | None, typer.Option("--project", help="Project ID or exact name.")
    ] = None,
    section: Annotated[
        str | None, typer.Option("--section", help="Section ID or exact name.")
    ] = None,
    label: Annotated[str | None, typer.Option("--label", help="Exact label name.")] = None,
    priority: Annotated[int | None, typer.Option("--priority", min=1, max=4)] = None,
    due_today: Annotated[bool, typer.Option("--due-today", help="Only tasks due today.")] = False,
    overdue: Annotated[bool, typer.Option("--overdue", help="Only overdue tasks.")] = False,
    include_all: Annotated[
        bool, typer.Option("--all", help="Include completed/deleted tasks while selecting.")
    ] = False,
    limit: Annotated[int | None, typer.Option("--limit", min=1)] = None,
    all_open: Annotated[
        bool, typer.Option("--all-open", help="Target all open tasks, even without filters.")
    ] = False,
    yes: Annotated[bool, typer.Option("--yes", help="Confirm the batch completion.")] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force", help="Allow batches larger than the default safety threshold."
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview affected tasks without changing Todoist."),
    ] = False,
    output_format: OutputOption = OutputFormat.JSON,
) -> None:
    """Complete a filtered set of tasks in one batch."""

    run_with_client(
        lambda client: TasksService(client).close_batch(
            project=project,
            section=section,
            label=label,
            priority=priority,
            due_today=due_today,
            overdue=overdue,
            include_all=include_all,
            limit=limit,
            all_open=all_open,
            confirm=yes,
            force=force,
            dry_run=dry_run,
        ),
        output_format,
    )


if __name__ == "__main__":
    app()
