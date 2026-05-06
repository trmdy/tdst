from __future__ import annotations

import json

import pytest

from todoist_agent_cli.config import Config
from todoist_agent_cli.errors import AuthError


def test_config_load_prefers_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("TODOIST_API_KEY", "env-key")
    monkeypatch.setenv("TDST_CONFIG_PATH", str(tmp_path / "config.json"))

    config = Config.load()

    assert config.api_key == "env-key"


def test_config_load_reads_saved_key(monkeypatch, tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"api_key": "saved-key"}))
    monkeypatch.delenv("TODOIST_API_KEY", raising=False)
    monkeypatch.setenv("TDST_CONFIG_PATH", str(config_path))

    config = Config.load()

    assert config.api_key == "saved-key"


def test_config_load_prompts_and_saves_when_missing(monkeypatch, tmp_path):
    config_path = tmp_path / "config.json"
    monkeypatch.delenv("TODOIST_API_KEY", raising=False)
    monkeypatch.setenv("TDST_CONFIG_PATH", str(config_path))
    monkeypatch.setattr("todoist_agent_cli.config._can_prompt", lambda: True)
    monkeypatch.setattr("todoist_agent_cli.config.getpass", lambda _prompt: "prompted-key")

    config = Config.load()

    assert config.api_key == "prompted-key"
    assert json.loads(config_path.read_text()) == {"api_key": "prompted-key"}


def test_config_load_errors_without_tty(monkeypatch, tmp_path):
    monkeypatch.delenv("TODOIST_API_KEY", raising=False)
    monkeypatch.setenv("TDST_CONFIG_PATH", str(tmp_path / "config.json"))
    monkeypatch.setattr("todoist_agent_cli.config._can_prompt", lambda: False)

    with pytest.raises(AuthError, match="Missing Todoist API key"):
        Config.load()
