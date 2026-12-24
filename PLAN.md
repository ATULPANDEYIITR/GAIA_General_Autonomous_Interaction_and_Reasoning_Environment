# GAIA delivery plan

## Definition of done

- [x] Preserve the starting commit on a recovery ref before changing the default branch.
- [x] Inspect the complete tracked source tree, baseline entry point, tests, and repository controls.
- [x] Provide a documented architecture and prioritized milestones.
- [x] Implement persistent, validated conversation sessions.
- [x] Implement a bounded orchestration loop and explicitly allowlisted tools.
- [x] Provide a transparent local fallback and optional OpenAI-compatible model adapter.
- [x] Deliver a responsive, accessible, same-origin dashboard.
- [x] Add request validation, API-token support, rate limiting, and security headers.
- [x] Add unit and HTTP integration coverage for core paths and security boundaries.
- [x] Add CI, linting, container build/runtime smoke checks, environment example, and operational documentation.
- [x] Verify a fresh GitHub Actions checkout, all test steps, Docker build, and HTTP health endpoint after push.
- [ ] Create the requested Git tag (not supported by the available GitHub write actions; recovery branch created instead).
- [ ] Deploy to a live host (no hosting target or deployment credentials were present; no new paid service was introduced).

## Prioritized milestones

1. **Core runtime** — typed configuration, SQLite session storage, tool allowlist, reasoner adapters, and request orchestration. Completed.
2. **Interaction surface** — responsive dashboard, session history, task outline, calculator, and UTC tool. Completed.
3. **Trust and operations** — input bounds, token gate, rate limits, secure headers, container hardening, CI, and documentation. Completed.
4. **Release verification** — local tests and smoke checks passed; fast-forward commits pushed; fresh hosted checkout, lint, test, Docker build, and runtime health checks passed. Git tag and live deployment remain unavailable for the reasons above.

## Scope decisions

- The repository contained only a print-based entry point and a placeholder test. GAIA is delivered as a provider-neutral interaction environment, not represented as artificial general intelligence.
- Python's standard library is sufficient for application runtime, so no runtime packages or paid services are required. Ruff is installed only in CI for linting.
- Local deterministic mode is the default. Remote model calls are opt-in and require both a model name and API key.
- The default bind address is loopback. Network exposure requires an API token and a TLS/access-control layer.
