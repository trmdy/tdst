"""Typed CLI errors with stable exit codes."""

from __future__ import annotations

from todoist_agent_cli import exit_codes


class CliError(Exception):
    """Base error surfaced to the CLI."""

    exit_code = exit_codes.REMOTE_ERROR

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(CliError):
    exit_code = exit_codes.USAGE_ERROR


class AuthError(CliError):
    exit_code = exit_codes.AUTH_ERROR


class RemoteError(CliError):
    exit_code = exit_codes.REMOTE_ERROR


class LookupFailure(CliError):
    exit_code = exit_codes.LOOKUP_ERROR


class SafetyError(CliError):
    exit_code = exit_codes.DESTRUCTIVE_BLOCKED

