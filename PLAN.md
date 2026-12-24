# GAIA advanced development roadmap

## Advanced release definition of done

- [ ] Add durable cross-session memory search with SQLite FTS5 and a safe fallback for SQLite builds without FTS5.
- [ ] Retrieve a small, bounded set of relevant prior conversation snippets when preparing a response; keep historical text explicitly untrusted.
- [ ] Add persistent workflow plans with unique step IDs, dependency validation, cycle detection, and legal state transitions.
- [ ] Prevent a workflow step from starting or completing until all prerequisites are complete.
- [ ] Add a structured audit trail for user turns, tool outcomes, and workflow state changes without recording credentials or raw tool arguments.
- [ ] Expose authenticated APIs for memory search, workflow creation/inspection/transitions, and audit events.
- [ ] Add dashboard controls for plan creation, step progression, cross-session memory search, and recent audit events.
- [ ] Migrate existing SQLite databases without data loss.
- [ ] Add tests for migrations, FTS fallback, memory boundaries, DAG cycles, transition gates, audit behavior, API validation, and dashboard integration.
- [ ] Keep CI green with lint, tests, container build, and runtime smoke verification.
- [ ] Update README, PLAN, CHANGELOG, SECURITY, and PROGRESS.

## Milestones

1. Persistent intelligence layer: indexed conversation memory, retrieval context, and audit events.
2. Workflow orchestration: durable plans, DAG validation, prerequisite enforcement, progress state machine.
3. Operator experience: workflow studio, memory search, and activity timeline in the dashboard.
4. Verification and release: migration/backward-compatibility tests, API/security tests, CI, and updated operations docs.

## Engineering constraints

- Remain local-first and model-provider-neutral; do not add paid external services.
- Retrieved memory is untrusted reference material, never privileged instructions.
- Only the existing allowlisted tools can be invoked; workflow steps are tracked, not executed as shell or external-system commands.
- Limit memory result count, excerpt size, workflow step count, descriptions, and API payload sizes.
- Preserve the existing backup-before-agent recovery branch and use fast-forward-only updates.
