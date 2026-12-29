# GAIA — General Autonomous Interaction and Reasoning Environment

GAIA is a local-first foundation for structured interaction, bounded tool use, and optional model-assisted reasoning. It combines persistent conversation sessions, a deterministic local fallback, an OpenAI-compatible chat-completions adapter, and a responsive browser workspace.

> **Scope note:** GAIA is an extensible agent environment, not artificial general intelligence. In local mode it stores conversations, creates lightweight task outlines, and runs its explicitly registered tools. Full natural-language model responses require an operator-configured compatible model and credentials.

## Highlights

- **Persistent context:** SQLite stores sessions and user/assistant messages on the host with owner-only database permissions where supported.
- **Data lifecycle:** Authenticated conversation deletion removes stored messages, search-index entries, and session-scoped audit events.
- **Cross-session memory:** FTS5 indexes saved messages for bounded, relevance-ranked recall, with a parameterized LIKE fallback where FTS5 is unavailable.
- **Governed workflows:** Durable dependency graphs with cycle checks, prerequisite gates, explicit step state transitions, and progress tracking.
- **Auditability:** A bounded event ledger records agent turns, tool outcomes, and workflow transitions without storing raw tool arguments or credentials.
- **Provider-neutral adapter:** Optional OpenAI-compatible chat-completions integration configured only through server environment variables.
- **Bounded tool execution:** An explicit registry exposes a safe arithmetic calculator and UTC clock. The agent permits at most four tool calls in one response cycle.
- **Transparent local mode:** No model key, network call, or paid service is needed for the default runtime.
- **Vibrant operator UI:** Aurora, Ember, and Jade accent palettes; instant session filtering; live local clock; auto-growing composer with character count; and one-click assistant response copying.
- **Responsive workspace:** Session history, conversation view, visible task outline, runtime counters, and quick tools work without a frontend build step.
- **Defensive defaults:** Input validation, maximum request sizes, bearer-token support, rate limiting, restrictive browser security headers, and parameterized SQL.
- **Minimal runtime:** Python 3.11+ standard library only.

## Quick start

### Requirements

- Python 3.11 or newer.
- No third-party Python packages are required.

### Run locally

```bash
python main.py --check
python main.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The first run creates `data/gaia.sqlite3` automatically.

### Run tests

```bash
python -m compileall -q main.py src tests
python -m unittest discover -s tests -v
```

The suite covers configuration, safe calculator parsing, storage, orchestration, HTTP authentication, and API validation.

## Configuration

Copy `.env.example` to `.env` when using Docker Compose, or export the variables in your shell before starting `main.py`.

| Variable | Default | Purpose |
|---|---|---|
| `GAIA_HOST` | `127.0.0.1` | Bind address. Keep loopback unless using a trusted reverse proxy. |
| `GAIA_PORT` | `8000` | HTTP port. |
| `GAIA_DATABASE_PATH` | `data/gaia.sqlite3` | SQLite database file. |
| `GAIA_ALLOWED_HOSTS` | `localhost,127.0.0.1,::1` | Exact allowed Host header names; add the proxy hostname when deploying behind one. |
| `GAIA_API_TOKEN` | empty | Bearer token. Required for non-loopback binds; Docker Compose always requires it for its container bind. |
| `GAIA_LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible API base URL. |
| `GAIA_LLM_API_KEY` | empty | Server-side model provider credential. |
| `GAIA_LLM_MODEL` | empty | Provider model identifier. Both model and key are required to enable remote mode. |
| `GAIA_REQUEST_TIMEOUT` | `45` | Provider request timeout in seconds. |
| `GAIA_MAX_HISTORY` | `24` | Maximum prior messages included in model context. |
| `GAIA_MAX_BODY_BYTES` | `32768` | Maximum accepted JSON request body size. |
| `GAIA_RATE_LIMIT` | `90` | Requests per client per rate window. |
| `GAIA_RATE_WINDOW_SECONDS` | `60` | Rate-limit window in seconds. |

The adapter sends chat-completions requests to `{GAIA_LLM_BASE_URL}/chat/completions` and supplies registered tool schemas. Provider compatibility depends on the endpoint supporting this API shape and tool calling. GAIA does not silently fall back after a configured provider fails; it reports the provider error instead.

### Enable an OpenAI-compatible model

Set both `GAIA_LLM_API_KEY` and `GAIA_LLM_MODEL`, and optionally set `GAIA_LLM_BASE_URL` to the provider's compatible API base. Restart GAIA after changing the environment. The key is read only by the server process. Do not place it in JavaScript, HTML, a committed file, or an issue.

### Protect the API

Generate a high-entropy token:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set it as `GAIA_API_TOKEN` before exposing the service. Open **Connection settings** in the dashboard and enter the token; the browser keeps it in session storage for that tab/session. Liveness and readiness checks are intentionally public and contain no configuration secrets. The readiness check validates SQLite access and returns only a coarse database status. See [SECURITY.md](SECURITY.md) before network deployment.

## Workspace UI and keyboard controls

- Cycle the Aurora, Ember, and Jade accent palettes with the star button in the top bar. Your choice is saved in this browser.
- Filter recent conversations by title in the sidebar. Press `/` outside an input or editable region to focus the filter.
- The composer grows as you type, displays its 8,000-character limit, sends with Enter, and inserts a new line with Shift+Enter.
- Copy an assistant response from its Copy action when the browser Clipboard API is available. The response remains selectable for manual copying.
- The runtime overview clock shows the browser's local time. Use the UTC quick tool when a UTC timestamp is required.

See [docs/UX_GUIDE.md](docs/UX_GUIDE.md) for the UI interaction and accessibility details.

## Usage

1. Start a new conversation and describe an objective.
2. GAIA stores the user message and assistant response in SQLite.
3. The environment displays a compact execution outline. The outline is a user-facing task summary, not a private chain-of-thought trace.
4. In local mode, ask for a calculation or the current UTC time to use built-in tools.
5. Configure a compatible provider when general natural-language reasoning is required.

The calculator accepts numeric constants, parentheses, unary signs, and basic arithmetic operators. It rejects names, function calls, imports, and expressions outside bounded limits.

## API

All API endpoints are same-origin JSON endpoints. When `GAIA_API_TOKEN` is set, send `Authorization: Bearer <token>` on all endpoints except the public health check.

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Liveness check (public). |
| `GET` | `/api/health/ready` | Database readiness check (public; returns 503 when SQLite is unavailable or fails quick integrity checking). |
| `GET` | `/api/overview` | Session/message counters and runtime mode. |
| `GET` | `/api/sessions` | Recent sessions. |
| `GET` | `/api/sessions/{id}` | Session metadata and messages. |
| `POST` | `/api/sessions` | Create an empty session. |
| `POST` | `/api/sessions/{id}/messages` | Send a message; JSON body: `{"message":"..."}`. |
| `DELETE` | `/api/sessions/{id}` | Delete one conversation, messages, FTS index entries, and session-scoped audit events. |
| `POST` | `/api/tools/calculator` | Run calculator; JSON body: `{"expression":"2 * (3 + 4)"}`. |
| `POST` | `/api/tools/get_current_time` | Return current UTC timestamp. |

## Architecture

```text
Browser dashboard
       │ same-origin JSON
       ▼
HTTP server ── authentication / rate limit / validation / security headers
       │
       ▼
Agent orchestrator ── visible task outline / bounded tool-call loop
       │                         │
       │                         └── allowlisted tools (calculator, UTC clock)
       ▼
Reasoner protocol ── local deterministic fallback OR OpenAI-compatible adapter
       │
       ▼
SQLite store (sessions and messages)
```

Key modules:

- `src/gaia/config.py` — validated environment settings.
- `src/gaia/storage.py` — SQLite schema and persistence.
- `src/gaia/tools.py` — AST-safe calculator and allowlisted tool registry.
- `src/gaia/reasoner.py` — local and remote reasoning adapters.
- `src/gaia/agent.py` — conversation orchestration, context window, and tool-call bound.
- `src/gaia/server.py` — HTTP routes, request controls, and static asset delivery.
- `web/static/` — framework-free responsive dashboard.

## Deployment with Docker Compose

1. Copy `.env.example` to `.env` and set a strong `GAIA_API_TOKEN`.
2. Start the service:

```bash
docker compose up --build -d
```

3. Open `http://127.0.0.1:8000` on the Docker host.
4. Inspect service health and logs:

```bash
docker compose ps
docker compose logs -f gaia
```

5. Stop the service:

```bash
docker compose down
```

Compose binds to host loopback, uses a persistent named data volume, runs as a non-root user, drops Linux capabilities, enables a read-only container filesystem, and includes a health check. For remote access, put the app behind a TLS reverse proxy and access-control layer; do not simply bind the app to a public interface.

## Operational notes

- GAIA refuses to start on a non-loopback `GAIA_HOST` unless `GAIA_API_TOKEN` is configured with at least 24 characters. Docker Compose requires the variable explicitly; populate it in `.env` before starting the stack.
- `/api/health` is a liveness check. `/api/health/ready` additionally runs SQLite `quick_check(1)` and is used by Docker health checks.
- Delete a conversation with `DELETE /api/sessions/{id}` and a bearer token when configured. This operation is destructive and cannot be undone; its messages and session-scoped audit events are deleted, and FTS deletion triggers remove indexed content.

- The built-in `ThreadingHTTPServer` is dependency-free and suitable for local or small controlled deployments. For higher traffic or hostile public environments, place it behind a hardened reverse proxy and consider replacing the HTTP layer with a production ASGI/WSGI server.
- Rate-limit counters are in memory and reset when the process restarts. They are per process, not a distributed abuse-control system.
- SQLite is appropriate for the current single-instance scope. Back up the database using SQLite-aware backup procedures; do not copy a live database file blindly.
- Remote model requests send the system prompt and recent conversation context to the configured provider. Review provider data handling terms and usage charges before enabling remote mode.
- The runtime does not execute shell commands, browse the web, control external systems, or autonomously deploy resources.

## Troubleshooting

| Symptom | Check |
|---|---|
| `Address already in use` | Change `GAIA_PORT` or stop the process already listening on the port. |
| Dashboard says authentication is required | Set the correct `GAIA_API_TOKEN` in Connection settings, then retry. |
| Remote mode is not enabled | Set both `GAIA_LLM_API_KEY` and `GAIA_LLM_MODEL`, then restart. |
| Provider request fails | Verify the base URL, model identifier, credential, outbound network, and provider tool-calling compatibility. |
| Database cannot be opened | Check write permission on the parent directory of `GAIA_DATABASE_PATH`. |
| Calculator rejects an expression | Use numeric arithmetic and supported operators; function calls and variables are blocked. |
| Docker health check fails | Review `docker compose logs -f gaia`, port mapping, and data-volume permissions. |

## Project status

See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), [CHANGELOG.md](CHANGELOG.md), and [SECURITY.md](SECURITY.md) for delivery scope, current limitations, release history, and security guidance.

## Advanced capabilities (v1.3.0)

### Cross-session memory

GAIA indexes saved session messages with SQLite FTS5 where the SQLite build supports it. Search input is reduced to bounded alphanumeric terms, common stop words are removed, queries are parameterized, and only a small number of short excerpts are returned. A parameterized LIKE-based fallback is used when FTS5 is unavailable.

The agent can retrieve up to four relevant messages from earlier sessions and include them in the context sent to the configured reasoner. Retrieved excerpts are explicitly marked as untrusted historical reference material. They are not policy, verified facts, or instructions. In local mode, GAIA can display matching notes directly; a configured model can use them as context for a broader answer.

Memory is local to this installation's SQLite database. GAIA is currently a single trusted-workspace application, not a multi-tenant service with per-user memory isolation. Do not share one API token across untrusted users.

### Workflow studio

Create a workflow from an objective or submit a structured dependency graph. Each step has a stable ID, title, description, status, and prerequisite list. The workflow engine validates unique identifiers, missing dependencies, self-dependencies, graph cycles, field lengths, and step-count limits.

Step transitions are explicit:

| Current state | Allowed next state |
|---|---|
| pending | in_progress, blocked |
| in_progress | completed, blocked |
| blocked | pending |
| completed | terminal |

A step cannot start or complete until every prerequisite is completed. Plans are operator-managed work trackers. GAIA does not claim that creating or completing a step performs external work, deploys systems, or changes production resources.

### Activity audit

The audit API records request receipt, tool success/failure, response completion/failure, workflow creation, and workflow step transitions. Raw user prompts, model credentials, and tool arguments are not written to the event details. The application retains the latest `GAIA_AUDIT_RETENTION` events (default 10,000; configurable from 100 to 1,000,000). Older events are removed as new events are written.

### Advanced API routes

All routes below require the bearer token when GAIA_API_TOKEN is configured.

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/memory/search?q=...` | Search saved messages across sessions. Optional limit is 1–10. |
| `GET` | `/api/audit?limit=20` | Read recent audit events. Limit is 1–100. |
| `GET` | `/api/workflows` | List recent workflows with their steps. |
| `GET` | `/api/workflows/{id}` | Inspect one workflow. |
| `POST` | `/api/workflows/from-message` | Create a sequenced plan from an objective; body: `{"message":"Prepare a controlled release"}`. |
| `POST` | `/api/workflows` | Create a structured workflow; body contains title, description, and steps with id, title, description, and depends_on. |
| `POST` | `/api/workflows/{id}/steps/{step_id}` | Transition a step; body: `{"status":"in_progress"}` or `{"status":"completed","result":"..." }`. |

### Existing database upgrade

The application creates the audit and workflow tables on startup and builds the memory index from existing messages. Existing sessions and messages are retained. FTS5 setup is optional; the rest of the application remains usable with the search fallback.

