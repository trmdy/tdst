from __future__ import annotations

import json

from todoist_agent_cli.output import OutputFormat, emit_success


def test_emit_success_json(capsys):
    emit_success({"ok": True, "value": 1}, OutputFormat.JSON)
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"ok": True, "value": 1}
    assert captured.err == ""

