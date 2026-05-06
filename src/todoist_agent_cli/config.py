"""Configuration loading."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from getpass import getpass
from pathlib import Path

from todoist_agent_cli.errors import AuthError


@dataclass(slots=True, frozen=True)
class Config:
    api_key: str
    api_base_url: str = "https://api.todoist.com/api/v1"

    @classmethod
    def load(cls) -> Config:
        api_key = os.getenv("TODOIST_API_KEY", "").strip()
        if api_key:
            return cls(api_key=api_key)

        api_key = load_saved_api_key()
        if api_key:
            return cls(api_key=api_key)

        api_key = prompt_for_api_key()
        if not api_key:
            raise AuthError("Missing Todoist API key.")
        save_api_key(api_key)
        return cls(api_key=api_key)


def default_config_path() -> Path:
    configured = os.getenv("TDST_CONFIG_PATH", "").strip()
    if configured:
        return Path(configured).expanduser()

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "tdst" / "config.json"

    xdg_config_home = os.getenv("XDG_CONFIG_HOME", "").strip()
    base_dir = Path(xdg_config_home).expanduser() if xdg_config_home else Path.home() / ".config"
    return base_dir / "tdst" / "config.json"


def load_saved_api_key() -> str:
    config_path = default_config_path()
    if not config_path.exists():
        return ""

    try:
        payload = json.loads(config_path.read_text())
    except (OSError, ValueError) as exc:
        raise AuthError(f"Failed to read saved Todoist config from {config_path}.") from exc

    return str(payload.get("api_key") or "").strip()


def prompt_for_api_key() -> str:
    if not _can_prompt():
        raise AuthError("Missing Todoist API key. Set TODOIST_API_KEY or run tdst interactively.")

    api_key = getpass("Todoist API key: ").strip()
    if not api_key:
        raise AuthError("No Todoist API key provided.")
    return api_key


def save_api_key(api_key: str) -> None:
    config_path = default_config_path()
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps({"api_key": api_key}, indent=2) + "\n")
        os.chmod(config_path, 0o600)
    except OSError as exc:
        raise AuthError(f"Failed to save Todoist API key to {config_path}.") from exc


def _can_prompt() -> bool:
    return bool(getattr(sys.stdin, "isatty", lambda: False)())
