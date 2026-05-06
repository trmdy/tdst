from __future__ import annotations

import pytest
from typer.testing import CliRunner


class FakeClient:
    def __init__(self, *, sync_reads=None, sync_writes=None):
        self.sync_reads = list(sync_reads or [])
        self.sync_writes = list(sync_writes or [])
        self.read_calls = []
        self.write_calls = []
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()

    def close(self):
        self.closed = True

    def sync_read(self, resource_types):
        self.read_calls.append(list(resource_types))
        if not self.sync_reads:
            return {}
        return self.sync_reads.pop(0)

    def sync_write(self, commands):
        self.write_calls.append(commands)
        if not self.sync_writes:
            return {"sync_status": {}}
        return self.sync_writes.pop(0)


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()

