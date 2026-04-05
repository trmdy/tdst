# Todoist Agent CLI — Technical Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build a macOS-friendly local CLI that wraps Todoist API v1 for agent-safe reads and writes with stable JSON output, deterministic behavior, and guarded destructive operations.

**Architecture:** Use a layered Python application: CLI layer for argument parsing and presentation, service layer for command orchestration and lookup resolution, and infrastructure layer for Todoist API sync transport. Keep Todoist quirks isolated in one client module. JSON schemas and exit codes should be stable and test-driven.

**Tech Stack:** Python 3.11+, Typer, httpx, pytest, pytest-mock, ruff, optionally pydantic for output models if it earns its keep. CLI command name: **`tdst`**.

---

## 1. Repo layout

Recommended layout:

```text
.
├── README.md
├── pyproject.toml
├── .env.example
├── docs/
│   ├── PRD.md
│   └── technical-plan.md
├── src/
│   └── todoist_agent_cli/
│       ├── __init__.py
│       ├── main.py
│       ├── exit_codes.py
│       ├── output.py
│       ├── config.py
│       ├── models.py
│       ├── resolvers.py
│       ├── services/
│       │   ├── __init__.py
│       │   ├── projects.py
│       │   ├── sections.py
│       │   └── tasks.py
│       └── infra/
│           ├── __init__.py
│           ├── todoist_client.py
│           └── sync_commands.py
└── tests/
    ├── test_doctor.py
    ├── test_projects.py
    ├── test_sections.py
    ├── test_tasks_add.py
    ├── test_tasks_list.py
    ├── test_tasks_update.py
    ├── test_tasks_complete.py
    ├── test_tasks_delete.py
    ├── test_output.py
    └── test_resolvers.py
```

---

## 2. Design choices

### 2.1 Language
Use Python. It’s the shortest path to a maintainable tool agents can inspect, modify, and run immediately on the Mac Studio.

### 2.2 CLI framework
Use **Typer** unless a concrete constraint appears. It gives clean command grouping, type-checked options, shell-friendly help, and easy testing with `CliRunner`.

### 2.3 HTTP client
Use **httpx** for simple sync calls and straightforward testing/mocking.

### 2.4 Data modeling
Keep models lightweight. Start with dataclasses or TypedDict-style structures. Pull in Pydantic only if validation/output consistency becomes painful.

### 2.5 Output strategy
- JSON is the default success output mode.
- Optional plain-text mode can exist for humans, but scripts and agents should not need extra flags.
- All errors go to stderr.
- stdout must remain parseable JSON for successful command execution.

### 2.6 Name resolution
Use exact matching first. If project or section lookup is ambiguous, fail with exit code 5 and force the caller to be explicit.

### 2.7 Mutations
All writes should route through one sync command builder so UUID generation and response parsing are consistent.

---

## 3. Internal modules

### 3.1 `infra/todoist_client.py`
Responsibilities:
- load auth token from config/env
- POST to `/api/v1/sync`
- expose `sync_read(resource_types)`
- expose `sync_write(commands)`
- normalize transport-level errors

### 3.2 `infra/sync_commands.py`
Responsibilities:
- build command payloads for item/project/section mutations
- generate UUIDs/temp IDs
- keep write payload construction out of command handlers

### 3.3 `resolvers.py`
Responsibilities:
- resolve project by ID or exact name
- resolve section by ID or exact name within a project
- resolve strict task IDs only in v1
- return explicit ambiguity/not-found errors

### 3.4 `services/projects.py`
Responsibilities:
- fetch project data
- shape it into CLI-facing output structures

### 3.5 `services/sections.py`
Responsibilities:
- fetch section data and project-scoped filtering

### 3.6 `services/tasks.py`
Responsibilities:
- filter/sort task lists
- create/update/complete/delete tasks
- coordinate resolver calls
- apply safety checks for destructive commands

### 3.7 `output.py`
Responsibilities:
- serialize JSON responses
- centralize human-readable output formatting
- ensure stdout/stderr discipline

### 3.8 `exit_codes.py`
Responsibilities:
- define named constants for all public exit codes
- reduce random integer soup across the codebase

---

## 4. Command surface for v1

### Read commands
- `doctor`
- `projects list`
- `projects get <project-ref>`
- `sections list --project <project-ref>`
- `sections get <section-id>`
- `tasks list [filters...]`
- `tasks get <task-id>`

### Write commands
- `tasks add <content>`
- `tasks update <task-id> [fields...]`
- `tasks complete <task-id...>`
- `tasks delete <task-id...> --yes`
- `tasks move <task-id...> --project <project-ref> [--section <section-ref>]`

### Nice-to-have if cheap
- `tasks relabel`
- `tasks reopen` if Todoist semantics are clean enough
- `--dry-run` on batch mutations

---

## 5. Data flow

### Read path
1. CLI parses arguments.
2. Service requests required sync resources.
3. Resolver maps names to IDs when needed.
4. Service filters and sorts entities.
5. Output layer renders JSON/plain text.
6. Command exits with code 0.

### Write path
1. CLI parses arguments.
2. Resolver validates project/section/task references.
3. Service performs safety checks.
4. Sync command builder constructs Todoist command payloads.
5. API client sends a single sync write.
6. Response parser maps results to per-item status.
7. Output layer renders result.

---

## 6. Task sorting and filtering rules

Default open-task list behavior should:
- exclude `checked`, `is_completed`, and `is_deleted`
- sort by `child_order`, then `added_at` where available, then `id`
- allow `--limit`
- allow project/section filtering before sorting

Be explicit in docs. Hidden sorting logic becomes future pain.

---

## 7. Error handling policy

### Validation errors
Examples:
- missing required argument
- mutually exclusive flags
- invalid priority value

Return exit code 2.

### Auth/config errors
Examples:
- missing `TODOIST_API_KEY`
- 401 from Todoist

Return exit code 3.

### Remote API failures
Examples:
- 5xx from Todoist
- malformed unexpected sync result
- network timeout

Return exit code 4.

### Lookup failures
Examples:
- unknown project name
- ambiguous section name

Return exit code 5.

### Safety gate failures
Examples:
- delete without `--yes`
- batch mutation above threshold without override

Return exit code 10.

---

## 8. Security and safety

- Never print the API key.
- Keep debug logging off by default.
- Redact auth headers in any trace output.
- Require `--yes` for delete.
- Consider `--force` for large batch mutate operations above a threshold like 20.
- Optionally support `--dry-run` on move/delete if easy.

---

## 9. Testing strategy

### 9.1 Unit tests
Cover:
- config loading
- exit code mapping
- resolver exact-match behavior
- task filtering/sorting
- sync command payload generation
- output formatting discipline

### 9.2 CLI tests
Use Typer `CliRunner` to verify:
- arguments and help text
- JSON stdout by default
- stderr on failures
- exit codes

### 9.3 Integration-ish tests
Mock Todoist sync responses to simulate:
- valid auth
- invalid auth
- project/section resolution
- successful writes
- partial batch failures

### 9.4 Real-profile smoke tests
Add a documented smoke-test script for Mac Studio:
- `doctor`
- `projects list`
- create test task in a designated project
- update it
- complete or delete it

Do this carefully so tests don’t trash real tasks.

---

## 10. Implementation phases

### Phase 0 — Bootstrap
Deliverables:
- repo scaffold
- package metadata
- linter/test config
- README skeleton
- docs committed

### Phase 1 — Core read path
Deliverables:
- auth/config
- sync read client
- `doctor`
- `projects list/get`
- `sections list/get`
- `tasks list/get`
- resolver tests

### Phase 2 — Core write path
Deliverables:
- sync command builder
- `tasks add`
- `tasks update`
- `tasks complete`
- `tasks delete`
- mutation tests

### Phase 3 — Safer batch ops
Deliverables:
- `tasks move`
- batch result shaping
- batch thresholds
- optional dry-run

### Phase 4 — Hardening
Deliverables:
- smoke test docs
- examples for agents
- package/install instructions
- release process for v0.1

---

## 11. Recommended initial milestones

### Milestone 0: Bootstrap and command contract
Definition of done:
- package scaffold exists
- console entrypoint is `tdst`
- JSON is the default success output mode
- exit code constants and top-level error handling are in place
- README explains install + command contract

### Milestone 1: Read-only core
Definition of done:
- `tdst doctor`
- `tdst projects list|get`
- `tdst sections list|get`
- `tdst tasks list|get`
- strict exact-match resolvers
- tested and working on Mac Studio

### Milestone 2: Safe single-task mutations
Definition of done:
- `tdst tasks add`
- `tdst tasks update`
- `tdst tasks complete`
- `tdst tasks delete --yes`
- no implicit project default for writes
- strict exit codes and tests

### Milestone 3: Batch operations and hardening
Definition of done:
- `tdst tasks move`
- batch result shaping is stable
- destructive batch guardrails are implemented
- smoke tests pass against real Todoist profile

### Milestone 4: Agent adoption
Definition of done:
- README includes copy-paste examples for Hermes/Codex/Jancsi
- CLI is reliable enough to replace raw Todoist API snippets for common flows
- v0.1 release notes and install path are documented

---

## 12. Detailed execution plan

### Task 1: Scaffold the Python project
**Objective:** Create a minimal but real Python package with runnable CLI entrypoint.

**Files:**
- Create: `pyproject.toml`
- Create: `src/todoist_agent_cli/__init__.py`
- Create: `src/todoist_agent_cli/main.py`
- Create: `README.md`

**Steps:**
1. Add package metadata and console script entrypoint `tdst`.
2. Add a bare Typer app with top-level command groups.
3. Add README install and quickstart placeholders.
4. Verify `python -m todoist_agent_cli.main --help` or installed script works.

### Task 2: Define public exit codes and error types
**Objective:** Stop error handling from turning into spaghetti.

**Files:**
- Create: `src/todoist_agent_cli/exit_codes.py`
- Create: `src/todoist_agent_cli/errors.py`
- Test: `tests/test_exit_codes.py`

**Steps:**
1. Define named constants and domain exceptions.
2. Map exceptions to exit codes centrally.
3. Add tests for each code path.

### Task 3: Implement config/auth loading
**Objective:** Read `TODOIST_API_KEY` and fail cleanly if missing.

**Files:**
- Create: `src/todoist_agent_cli/config.py`
- Test: `tests/test_doctor.py`

**Steps:**
1. Implement env loading.
2. Add validation helper.
3. Add `doctor` command that verifies auth is present before remote call.
4. Add remote check mode that calls Todoist.

### Task 4: Implement sync read client
**Objective:** Encapsulate Todoist sync read behavior.

**Files:**
- Create: `src/todoist_agent_cli/infra/todoist_client.py`
- Test: `tests/test_todoist_client.py`

**Steps:**
1. Implement `sync()` transport helper.
2. Implement `read_resources(resource_types)`.
3. Normalize response parsing and remote errors.
4. Test success, timeout, 401, malformed response.

### Task 5: Implement output layer
**Objective:** Guarantee clean stdout/stderr separation.

**Files:**
- Create: `src/todoist_agent_cli/output.py`
- Test: `tests/test_output.py`

**Steps:**
1. Add JSON response writer.
2. Add human formatter helpers.
3. Add error writer.
4. Test parseable stdout in JSON mode.

### Task 6: Implement project and section services + resolvers
**Objective:** Resolve project/section references without API ugliness leaking upward.

**Files:**
- Create: `src/todoist_agent_cli/resolvers.py`
- Create: `src/todoist_agent_cli/services/projects.py`
- Create: `src/todoist_agent_cli/services/sections.py`
- Test: `tests/test_resolvers.py`
- Test: `tests/test_projects.py`
- Test: `tests/test_sections.py`

**Steps:**
1. Implement exact ID/name project resolution.
2. Implement project-scoped section resolution.
3. Add ambiguity and not-found errors.
4. Expose list/get service functions.

### Task 7: Implement task list/get
**Objective:** Deliver a read-only tool that’s already useful.

**Files:**
- Create: `src/todoist_agent_cli/services/tasks.py`
- Modify: `src/todoist_agent_cli/main.py`
- Test: `tests/test_tasks_list.py`

**Steps:**
1. Implement task filtering.
2. Implement deterministic sort.
3. Add `tasks list` and `tasks get` commands.
4. Test project/section/priority filters.

### Task 8: Implement sync write command builder
**Objective:** Centralize UUID generation and mutation payload construction.

**Files:**
- Create: `src/todoist_agent_cli/infra/sync_commands.py`
- Test: `tests/test_sync_commands.py`

**Steps:**
1. Implement item add/update/complete/delete builders.
2. Implement move helper using update payloads.
3. Test generated command shapes.

### Task 9: Implement `tasks add`
**Objective:** Create tasks safely with project/section resolution.

**Files:**
- Modify: `src/todoist_agent_cli/services/tasks.py`
- Modify: `src/todoist_agent_cli/main.py`
- Test: `tests/test_tasks_add.py`

**Steps:**
1. Validate input options.
2. Resolve project/section.
3. Submit sync write.
4. Return created-task summary in JSON/plain modes.

### Task 10: Implement `tasks update`
**Objective:** Allow partial updates without weird side effects.

**Files:**
- Modify: `src/todoist_agent_cli/services/tasks.py`
- Modify: `src/todoist_agent_cli/main.py`
- Test: `tests/test_tasks_update.py`

**Steps:**
1. Validate at least one field changed.
2. Support move between project/section.
3. Submit update command.
4. Verify response shaping.

### Task 11: Implement `tasks complete`
**Objective:** Support one or many task completions with clear results.

**Files:**
- Modify: `src/todoist_agent_cli/services/tasks.py`
- Modify: `src/todoist_agent_cli/main.py`
- Test: `tests/test_tasks_complete.py`

**Steps:**
1. Build one completion command per task ID.
2. Return batch result structure.
3. Test single and multi-ID cases.

### Task 12: Implement `tasks delete`
**Objective:** Make deletion possible but annoying enough to prevent accidents.

**Files:**
- Modify: `src/todoist_agent_cli/services/tasks.py`
- Modify: `src/todoist_agent_cli/main.py`
- Test: `tests/test_tasks_delete.py`

**Steps:**
1. Require `--yes`.
2. Add optional batch threshold for extra guardrails.
3. Return structured deletion result.
4. Test blocked vs allowed behavior.

### Task 13: Implement `tasks move`
**Objective:** Cover one of the most common cleanup actions.

**Files:**
- Modify: `src/todoist_agent_cli/services/tasks.py`
- Modify: `src/todoist_agent_cli/main.py`
- Test: `tests/test_tasks_move.py`

**Steps:**
1. Resolve destination project/section.
2. Build update commands for all task IDs.
3. Add optional dry-run if straightforward.
4. Test multi-task moves.

### Task 14: Add smoke test and agent examples
**Objective:** Make adoption easy and regression obvious.

**Files:**
- Create: `scripts/smoke_test.sh`
- Modify: `README.md`
- Create: `docs/examples-for-agents.md`

**Steps:**
1. Add a safe smoke test flow.
2. Add copy-paste examples for Hermes/Jancsi.
3. Document expected env vars and exit codes.

---

## 13. Example command contracts

### `projects list`
```json
{
  "projects": [
    {
      "id": "6g6G9WCrj8p9vgcx",
      "name": "Tobber",
      "is_inbox_project": false,
      "parent_id": null
    }
  ]
}
```

### `tasks add ...`
```json
{
  "ok": true,
  "task": {
    "id": "temp-or-real-id",
    "content": "Review PRD",
    "project_id": "6g6G9WCrj8p9vgcx",
    "section_id": "6gJ8r38m5p3Xq27j",
    "priority": 4
  }
}
```

### blocked delete
```json
{
  "ok": false,
  "error": {
    "code": "confirmation_required",
    "message": "Refusing to delete tasks without --yes"
  }
}
```

---

## 14. Recommendation on defaults

My call:
- Use **JSON as the default output mode**. Don’t make agents ask for the sane mode every single time.
- Do **not** silently default writes to `Tobber` in the base CLI. Require explicit project intent.
- Use the short command name **`tdst`**.
- Keep name lookup strict.
- Keep command set narrow and harden it before adding workflow sugar.

That’ll make the tool boring in the best possible way.
