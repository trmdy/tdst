"""stdout/stderr helpers."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Any

import typer


class OutputFormat(StrEnum):
    JSON = "json"
    TEXT = "text"


def emit_success(payload: Any, output_format: OutputFormat) -> None:
    if output_format == OutputFormat.TEXT:
        typer.echo(_to_text(payload))
        return
    typer.echo(json.dumps(payload, indent=2, sort_keys=True, default=str))


def emit_error(message: str) -> None:
    typer.echo(message, err=True)


def _to_text(payload: Any) -> str:
    if isinstance(payload, list):
        return "\n".join(_to_text(item) for item in payload)
    if isinstance(payload, dict):
        if "content" in payload and "id" in payload:
            return f'{payload["id"]}: {payload["content"]}'
        if "name" in payload and "id" in payload:
            return f'{payload["id"]}: {payload["name"]}'
        if "results" in payload:
            return _to_text(payload["results"])
        return json.dumps(payload, sort_keys=True, default=str)
    return str(payload)

