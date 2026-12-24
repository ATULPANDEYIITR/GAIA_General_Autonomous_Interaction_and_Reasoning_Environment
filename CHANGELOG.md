# Changelog

All notable changes to GAIA are documented here.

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
