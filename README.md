# tdst

`tdst` is a small, agent-friendly Todoist CLI. It wraps Todoist's API v1 sync
endpoint behind predictable commands, JSON-first output, stable exit codes, and
guardrails for destructive batch operations.

It is built for local automation and coding agents that need to read, create,
update, move, complete, delete, and reprioritize Todoist tasks without carrying
Todoist API details in every prompt or script.

## Features

- JSON output by default, with plain text available through `--format text`
- Project, section, and task listing with exact lookup behavior
- Task creation and partial task updates
- Batch complete, delete, move, relabel, close, and reprioritize commands
- Dry-run support for batch mutations
- Explicit confirmation for destructive deletes and filtered batch completion
- Todoist `429` retry handling that honors `Retry-After`
- Saved local API-key config, with `TODOIST_API_KEY` env var support

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) for the recommended local workflow
- A Todoist API token from Todoist settings

## Installation

Install directly from GitHub:

```bash
uv tool install git+https://github.com/trmdy/tdst.git
```

Or clone and run from a local checkout:

```bash
git clone https://github.com/trmdy/tdst.git
cd tdst
uv run tdst doctor
```

## Authentication

Use either an environment variable:

```bash
export TODOIST_API_KEY=your_todoist_api_key_here
uv run tdst doctor
```

Or run `tdst doctor` interactively and paste the token when prompted. The CLI
saves the token in the local user config directory with restrictive file
permissions.

Do not commit real tokens. `.env` files are ignored; `.env.example` is the only
environment template intended for git.

## Commands

```bash
tdst doctor
tdst projects list
tdst projects get <project-ref>
tdst sections list --project <project-ref>
tdst sections get <section-ref>
tdst tasks list [--project ...] [--section ...] [--label ...] [--priority ...] [--due-today] [--overdue] [--all] [--limit N]
tdst tasks get <task-id>
tdst tasks add <content> [--project ...] [--section ...] [--description ...] [--label ...] [--priority ...] [--due ...] [--deadline ...]
tdst tasks update <task-id> [--content ...] [--description ...] [--label ...] [--clear-labels] [--priority ...] [--due ...] [--clear-due] [--deadline ...] [--clear-deadline] [--project ...] [--section ...]
tdst tasks reprioritize <task-id=priority...> [--update ...] [--stdin] [--force] [--dry-run]
tdst tasks complete <task-id...> [--task-id ...] [--stdin] [--force] [--dry-run]
tdst tasks delete <task-id...> [--task-id ...] [--stdin] --yes [--force] [--dry-run]
tdst tasks move <task-id...> [--task-id ...] [--stdin] [--project ...] [--section ...] [--force] [--dry-run]
tdst tasks relabel <task-id...> [--task-id ...] [--stdin] [--add-label ...] [--remove-label ...] [--clear] [--force] [--dry-run]
tdst tasks close-batch [filters...] [--all-open] [--yes] [--force] [--dry-run]
```

## Examples

List today's tasks:

```bash
tdst tasks list --due-today
```

Create an urgent task:

```bash
tdst tasks add "Reply to customer" --project Inbox --priority 4 --due today
```

Update many priorities in one API write:

```bash
tdst tasks reprioritize 123=4 456=2 789=1
```

Or with JSON stdin:

```bash
printf '{"updates":[{"id":"123","priority":4},{"id":"456","priority":2}]}' \
  | tdst tasks reprioritize --stdin
```

Preview a batch delete without changing Todoist:

```bash
tdst tasks delete 123 456 --yes --dry-run
```

## Batch Input

Batch commands accept task IDs as positional arguments. You can also repeat
`--task-id`, or pass `--stdin` with newline-separated IDs, a JSON array, or a
JSON object like:

```json
{"task_ids": ["123", "456"]}
```

`tasks reprioritize --stdin` accepts newline-separated `task_id=priority`, a
JSON object mapping task IDs to priorities, or:

```json
{"updates": [{"id": "123", "priority": 3}]}
```

## Batch Safety

- Batch mutation commands require `--force` when more than 20 tasks are targeted.
- `tasks reprioritize` sends all priority changes in one Todoist sync write to
  avoid per-task rate-limit pressure.
- `tasks delete` always requires `--yes`.
- `tasks close-batch` requires either at least one filter or `--all-open`.
- `tasks close-batch` also requires `--yes` unless you are using `--dry-run`.
- `--dry-run` previews affected tasks without changing Todoist.

## Output Contract

- Success output defaults to JSON on stdout.
- Errors go to stderr.
- Exit codes:
  - `0` success
  - `2` usage or validation error
  - `3` auth or config error
  - `4` remote API failure
  - `5` lookup ambiguity or not found
  - `10` destructive action blocked

## Development

Run checks:

```bash
uv run ruff check .
uv run pytest
```

## Docs

- `docs/PRD.md`
- `docs/technical-plan.md`
