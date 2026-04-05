# Product Requirements Document — Todoist Agent CLI

## 1. Summary

We need a local-first CLI on Tormod's Mac Studio that wraps the Todoist API in a way that is dramatically easier for agents to use than the raw API. The CLI should expose a small set of predictable, machine-friendly commands for reading, creating, updating, moving, completing, and deleting Todoist tasks and metadata.

The product is not a generic end-user Todoist clone. It is an **agent tool**: optimized for Hermes, Tobber, Jancsi, Codex, and other automation flows that need dependable output, stable exit codes, safe destructive operations, and zero ambiguity.

Working name: **todoist-agent-cli**.

---

## 2. Problem

Today, agents interact with Todoist through raw HTTP calls to Todoist API v1. That works, but it is clunky and brittle:

- Every agent has to remember Todoist's sync API semantics.
- Reads require shaping `resource_types`, sync tokens, and local filtering.
- Writes require generating UUIDs and command payloads correctly.
- Error messages are noisy and inconsistent.
- Agent prompts waste tokens explaining the API over and over.
- Safety around destructive actions is too ad hoc.
- Cross-agent consistency is weak.

Net result: too much prompt overhead, too much room for dumb mistakes, and too little leverage.

---

## 3. Product Goal

Build a CLI that becomes the canonical way agents on the Mac Studio interact with Tormod's Todoist account.

The CLI must:

1. Make common Todoist actions obvious and short.
2. Return structured output by default or via an explicit machine mode.
3. Reduce prompt complexity for all agent workflows.
4. Be safe for destructive operations.
5. Be scriptable, composable, and fast.
6. Hide Todoist API quirks behind a clean interface.

---

## 4. Non-Goals

These are explicitly out of scope for v1 unless implementation turns out to be nearly free:

- Full parity with every Todoist feature.
- Rich TUI or GUI.
- Multi-user authentication.
- OAuth flow.
- Web dashboard.
- Background daemon.
- Natural-language parsing of arbitrary human requests.
- Sync conflict resolution beyond what Todoist already handles.
- Replacing Todoist itself as the source of truth.

---

## 5. Primary Users

### Primary
- Hermes / Tobber
- Jancsi
- Codex / Claude Code / other coding agents running on Tormod's systems
- Tormod in terminal when he wants fast direct control

### Secondary
- Future scripts, cron jobs, and automations
- Other local tools that need a stable Todoist abstraction layer

---

## 6. Core Use Cases

### U1. Read current Todoist state safely and fast
Agent needs to list projects, sections, labels, and tasks without dealing with raw sync payloads.

### U2. Add a task to the right place
Agent needs to create a task in a project/section with labels, due date, description, and priority.

### U3. Triage task batches
Agent needs to fetch open tasks for a project, present them, and then batch-complete, move, relabel, or delete approved items.

### U4. Update tasks deterministically
Agent needs to modify content, description, dates, project, or section without doing guessy fuzzy stuff.

### U5. Handle failures cleanly
If Todoist rejects a command or auth is broken, the CLI should produce short, useful error output and the right exit code.

### U6. Avoid footguns
Deleting or mass-updating tasks should require an explicit destructive mode or confirmation bypass flag.

---

## 7. UX Principles

1. **Agent-first, human-usable.**
   Commands should be compact enough for agents and readable enough for Tormod.

2. **Structured beats pretty.**
   JSON output matters more than fancy tables.

3. **Deterministic behavior.**
   Same input should yield the same output shape.

4. **Short commands, no magic.**
   Avoid cleverness that makes behavior hard to predict.

5. **Safe by default.**
   Destructive actions require explicit intent.

6. **Fast failure.**
   Missing auth, bad IDs, and invalid options should fail immediately and clearly.

---

## 8. Functional Requirements

## 8.1 Authentication and config

The CLI must:
- Read Todoist auth from `TODOIST_API_KEY` by default.
- Optionally support config-file indirection later, but env-var support is required in v1.
- Expose a `doctor` or `auth check` command that verifies connectivity.
- Use Todoist API **v1 sync endpoint** as the canonical backend.

### Acceptance criteria
- Running `todoist-agent doctor` returns success when the key is valid.
- Invalid/missing key returns non-zero exit code and short actionable message.

---

## 8.2 Project discovery

The CLI must support:
- `projects list`
- `projects get <id-or-name>`
- optional filtering by exact name

### Acceptance criteria
- JSON output includes stable fields at minimum: `id`, `name`, `is_inbox_project`, `parent_id` where available.
- Name lookup fails clearly if ambiguous.

---

## 8.3 Section discovery

The CLI must support:
- `sections list --project <id-or-name>`
- `sections get <id>`

### Acceptance criteria
- Agent can resolve section IDs without manually parsing sync blobs.

---

## 8.4 Task listing

The CLI must support:
- `tasks list`
- filters: `--project`, `--section`, `--label`, `--priority`, `--due-today`, `--overdue`, `--all`, `--limit`
- open tasks only by default
- deterministic sort order

### Acceptance criteria
- JSON output exposes enough fields to support agent workflows: `id`, `content`, `description`, `project_id`, `section_id`, `labels`, `priority`, `due`, `deadline`, `added_at`, `child_order`, completion/deletion flags.
- Default behavior excludes completed/deleted tasks.

---

## 8.5 Task creation

The CLI must support:
- `tasks add`
- content required
- optional `--project`, `--section`, `--description`, `--label`, `--priority`, `--due`, `--deadline`
- optional `--json` output with created task summary

### Acceptance criteria
- A task can be created in project `Tobber` by name.
- If section name is provided, it resolves within the chosen project.
- Invalid project/section names fail clearly.

---

## 8.6 Task update

The CLI must support:
- `tasks update <task-id>`
- update content, description, due, deadline, labels, priority
- move to another project/section

### Acceptance criteria
- Partial updates work without requiring the caller to resend the whole object.
- Task ID resolution is strict; no fuzzy guessing in v1.

---

## 8.7 Task completion and deletion

The CLI must support:
- `tasks complete <task-id...>`
- `tasks delete <task-id...>`
- batch support for multiple IDs
- `--yes` or equivalent explicit destructive bypass for delete
- optional `--json`

### Acceptance criteria
- Delete without explicit confirmation flag fails.
- Batch completion returns a per-item result structure.

---

## 8.8 Batch operations

The CLI should support:
- `tasks move --to-project ... --task-id ...`
- `tasks relabel`
- `tasks close-batch`
- input from repeated flags and newline/stdin JSON later if cheap

### Acceptance criteria
- Multi-command sync writes happen in one request where sensible.
- Result maps success/failure per task.

---

## 8.9 Output modes

The CLI must support:
- machine-friendly JSON mode
- sensible plain-text mode for humans
- stable field naming
- errors to stderr

### Acceptance criteria
- `--json` always emits valid JSON only on stdout.
- Errors never pollute JSON stdout.

---

## 8.10 Exit codes

The CLI must define stable exit semantics at minimum:
- `0` success
- `2` usage / validation error
- `3` auth/config error
- `4` remote API failure
- `5` lookup ambiguity / not found condition when command expected a unique match
- `10` destructive action blocked for missing confirmation

### Acceptance criteria
- Exit codes are documented and covered by tests.

---

## 8.11 Safety rails

The CLI must:
- require explicit confirmation bypass for deletes
- optionally require explicit flag for mutating >N tasks in one command
- support dry-run for mutating batch commands if feasible in v1

### Acceptance criteria
- Accidental bulk deletion is materially harder than intentional deletion.

---

## 9. Command Design Direction

Illustrative shape, not gospel:

```bash
todoist-agent doctor
todoist-agent projects list --json
todoist-agent sections list --project Tobber --json
todoist-agent tasks list --project Tobber --limit 50 --json
todoist-agent tasks add "Review PRD" --project Tobber --section "CLI-kjerne" --priority 4 --json
todoist-agent tasks update 123456 --content "Review final PRD" --json
todoist-agent tasks complete 123456 789012 --json
todoist-agent tasks delete 123456 --yes --json
```

Aliases are welcome if they stay boring and obvious.

---

## 10. Recommended Technical Constraints

- Local CLI only for v1.
- Must run cleanly on macOS on the Mac Studio.
- Must prefer standard library and low-dependency approach unless a library clearly earns its keep.
- Must use Todoist API v1 sync endpoint because older endpoints are busted in this environment.
- Must be easy for agents to install and call from shell.

---

## 11. Success Metrics

A successful v1 means:

1. Hermes can perform >90% of routine Todoist interactions without raw curl/Python API snippets.
2. Typical task operations take one CLI command instead of custom API scaffolding.
3. Agent prompts no longer need to explain Todoist API command payloads.
4. Failures are understandable in one read.
5. Tormod trusts the tool enough to make it the default Todoist control layer for agents.

---

## 12. Risks

### R1. Overengineering
Trying to support every Todoist edge case in v1 will bog the project down.

**Mitigation:** keep v1 focused on high-frequency agent workflows.

### R2. Hidden Todoist API weirdness
Sync API write semantics can be annoying.

**Mitigation:** isolate API logic behind a dedicated client module and hammer it with tests.

### R3. Ambiguous name resolution
Project and section names can collide or be fuzzy.

**Mitigation:** default to strict matching and explicit errors.

### R4. Unsafe deletes
Agents can absolutely nuke the wrong tasks if the interface is sloppy.

**Mitigation:** hard confirmation gates and batch thresholds.

---

## 13. Open Questions

1. Final language choice: Python is the pragmatic default, but should we consider Go for single-binary distribution?
2. Should JSON be opt-in via `--json` or the default when stdout is not a TTY?
3. Should task creation default to project `Tobber` when no project is specified, or should that only happen in agent wrappers above this CLI?
4. Do we want newline-delimited JSON batch input in v1 or save that for v1.1?
5. Should the CLI own higher-level workflows like inbox triage, or should those live in separate agent scripts using the primitive commands?

---

## 14. Recommendation

Build v1 in **Python 3.11+** with **Typer** or **Click/Typer-style ergonomics**, a thin Todoist sync client, strict resolvers, strong JSON mode, and aggressive tests. Keep the command surface small and solid instead of sprawling.

That’s the right trade: boring, scriptable, maintainable.
