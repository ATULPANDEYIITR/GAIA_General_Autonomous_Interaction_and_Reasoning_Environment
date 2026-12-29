# GAIA advanced development roadmap

## Advanced release definition of done

- [x] Add durable cross-session memory search with SQLite FTS5 and a safe fallback for SQLite builds without FTS5.
- [x] Retrieve a small, bounded set of relevant prior conversation snippets when preparing a response; keep historical text explicitly untrusted.
- [x] Add persistent workflow plans with unique step IDs, dependency validation, cycle detection, and legal state transitions.
- [x] Prevent a workflow step from starting or completing until all prerequisites are complete.
- [x] Add a structured audit trail for user turns, tool outcomes, and workflow state changes without recording credentials or raw tool arguments.
- [x] Expose authenticated APIs for memory search, workflow creation/inspection/transitions, and audit events.
- [x] Add dashboard controls for plan creation, step progression, cross-session memory search, and recent audit events.
- [x] Migrate existing SQLite databases without data loss.
- [x] Add tests for migrations, FTS fallback, memory boundaries, DAG cycles, transition gates, audit behavior, API validation, and dashboard integration.
- [x] Keep CI green with lint, tests, container build, and runtime smoke verification.
- [x] Update README, PLAN, CHANGELOG, SECURITY, and PROGRESS.

## Milestones

1. Persistent intelligence layer: indexed conversation memory, retrieval context, and audit events. Implemented.
2. Workflow orchestration: durable plans, DAG validation, prerequisite enforcement, progress state machine. Implemented.
3. Operator experience: workflow studio, memory search, and activity timeline in the dashboard. Implemented.
4. Verification and release: migration/backward-compatibility tests, API/security tests, CI, and updated operations docs. Completed; GitHub Actions run #8 passed.

## Engineering constraints

- Remain local-first and model-provider-neutral; do not add paid external services.
- Retrieved memory is untrusted reference material, never privileged instructions.
- Only the existing allowlisted tools can be invoked; workflow steps are tracked, not executed as shell or external-system commands.
- Limit memory result count, excerpt size, workflow step count, descriptions, and API payload sizes.
- Audit metadata is capped at 10,000 recent events and excludes tool arguments and secrets.
- Preserve the existing backup-before-agent recovery branch and use fast-forward-only updates.


## v1.2 operations and data-lifecycle milestone

- [x] Require API bearer authentication for non-loopback and wildcard network bindings.
- [x] Make Docker Compose fail fast when the required API token is absent.
- [x] Add a database readiness endpoint using SQLite quick integrity checking.
- [x] Use readiness checks for Docker health reporting.
- [x] Add authenticated conversation deletion with message, FTS index, and session-audit cleanup.
- [x] Add dashboard deletion controls with an explicit confirmation step.
- [x] Add unit and HTTP integration coverage for configuration, readiness, and deletion.
- [x] Verify the complete branch with GitHub Actions before considering the milestone release-ready.

The v1.2 work preserves the local-first standard-library architecture and the existing single-workspace boundary. It does not introduce multi-tenant claims or external tool execution.


### Audit retention policy
- [x] Make event-count retention configurable at startup with a validated upper bound.
- [x] Keep the most recent configured events and prune older rows as new events are written.
- [x] Cover retention configuration and persistence behavior with automated tests.


## v1.3 workspace experience milestone

- [x] Add three selectable accent palettes with browser-persisted preference.
- [x] Add session-title filtering and a keyboard shortcut.
- [x] Add a live browser-local clock to the runtime overview.
- [x] Add an auto-growing composer and live character-limit feedback.
- [x] Add assistant response copy actions with Clipboard API error handling.
- [x] Add same-origin theme stylesheet serving and frontend contract tests.
- [x] Document UI interactions, keyboard behavior, accessibility, and asset boundaries.
