from __future__ import annotations

import json

from conftest import FakeClient

from todoist_agent_cli.errors import AuthError
from todoist_agent_cli.main import app


def test_doctor_returns_user_json(monkeypatch, runner):
    client = FakeClient(
        sync_reads=[{"user": {"id": "u1", "email": "me@example.com", "full_name": "Me"}}]
    )
    monkeypatch.setattr("todoist_agent_cli.main.build_client", lambda: client)

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "ok": True,
        "user": {"email": "me@example.com", "full_name": "Me", "id": "u1"},
    }


def test_doctor_returns_auth_error_exit_code(monkeypatch, runner):
    def _raise():
        raise AuthError("Missing TODOIST_API_KEY.")

    monkeypatch.setattr("todoist_agent_cli.main.build_client", _raise)

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == 3
    assert "Missing TODOIST_API_KEY." in result.stderr


def test_bare_tdst_triggers_config_bootstrap_then_help(monkeypatch, runner):
    calls = []

    def _load():
        calls.append("load")
        return object()

    monkeypatch.setattr("todoist_agent_cli.main.Config.load", _load)

    result = runner.invoke(app, [])

    assert result.exit_code == 0
    assert calls == ["load"]
    assert "Agent-first Todoist CLI." in result.stdout
