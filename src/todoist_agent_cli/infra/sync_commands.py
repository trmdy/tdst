"""Builders for Todoist sync commands."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4


@dataclass(slots=True, frozen=True)
class BuiltCommand:
    uuid: str
    command: dict[str, Any]
    reference_id: str | None = None
    temp_id: str | None = None


def build_add_task(args: dict[str, Any]) -> BuiltCommand:
    temp_id = str(uuid4())
    command_uuid = str(uuid4())
    return BuiltCommand(
        uuid=command_uuid,
        temp_id=temp_id,
        command={
            "type": "item_add",
            "uuid": command_uuid,
            "temp_id": temp_id,
            "args": args,
        },
    )


def build_update_task(task_id: str, args: dict[str, Any]) -> BuiltCommand:
    command_uuid = str(uuid4())
    return BuiltCommand(
        uuid=command_uuid,
        reference_id=task_id,
        command={
            "type": "item_update",
            "uuid": command_uuid,
            "args": {"id": task_id, **args},
        },
    )


def build_move_task(task_id: str, args: dict[str, Any]) -> BuiltCommand:
    command_uuid = str(uuid4())
    return BuiltCommand(
        uuid=command_uuid,
        reference_id=task_id,
        command={
            "type": "item_move",
            "uuid": command_uuid,
            "args": {"id": task_id, **args},
        },
    )


def build_close_task(task_id: str) -> BuiltCommand:
    command_uuid = str(uuid4())
    return BuiltCommand(
        uuid=command_uuid,
        reference_id=task_id,
        command={
            "type": "item_close",
            "uuid": command_uuid,
            "args": {"id": task_id},
        },
    )


def build_delete_task(task_id: str) -> BuiltCommand:
    command_uuid = str(uuid4())
    return BuiltCommand(
        uuid=command_uuid,
        reference_id=task_id,
        command={
            "type": "item_delete",
            "uuid": command_uuid,
            "args": {"id": task_id},
        },
    )

