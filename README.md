# tdst

Short, agent-first Todoist CLI for Tormod's Mac Studio.

## Status
Planning repo. PRD and technical plan are in `docs/`.

## Docs
- `docs/PRD.md`
- `docs/technical-plan.md`

## Locked decisions
- Command name: `tdst`
- Default success output: JSON
- No hidden default project for write commands
- Strict exact-match lookup behavior in v1

## Milestones
- Milestone 0: bootstrap and command contract
- Milestone 1: read-only core
- Milestone 2: safe single-task mutations
- Milestone 3: batch operations and hardening
- Milestone 4: agent adoption
