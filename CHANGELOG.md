# Changelog

All notable changes to GAIA are documented here.

## [1.1.0] - 2026-12-24

### Added
- SQLite FTS5 cross-session memory retrieval with a parameterized fallback and bounded, untrusted context excerpts.
- Local-mode memory recall that surfaces matching historical notes without pretending to provide model-level reasoning.
- Persistent dependency-aware workflows with DAG validation, cycle detection, prerequisite gating, and explicit state transitions.
- Workflow creation, inspection, and transition API routes plus a dashboard workflow studio.
- Structured audit events for agent requests, tool outcomes, and workflow transitions, retaining the latest 10,000 events.
- Dashboard memory search and recent activity audit panels.
- Migration coverage for existing databases and security tests for new API surfaces.

### Security
- Retrieved historical text is explicitly marked as untrusted context.
- Workflow steps are tracking records only and do not execute external side effects.
- Audit records omit raw user prompts, provider credentials, and tool arguments.

## [1.0.0] - 2026-12-24

### Added
- Persistent SQLite-backed sessions and message history.
- Local deterministic reasoning fallback and optional OpenAI-compatible chat-completions adapter.
- Bounded agent tool loop with an allowlisted safe calculator and UTC clock.
- Responsive, keyboard-friendly browser dashboard with session history, runtime metrics, quick tools, and visible task outlines.
- Same-origin JSON API with request-size limits, bearer-token support, in-memory rate limiting, and security headers.
- Unit and HTTP integration tests, GitHub Actions CI, Dockerfile, Compose deployment, security policy, and complete setup documentation.

### Security
- Calculator uses an AST allowlist rather than dynamic code execution.
- Model credentials remain server-side and are never exposed by the dashboard.
- Default runtime binds to loopback; API authentication can be enabled for network access.
