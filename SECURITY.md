# Security policy

## Supported baseline

GAIA is a local-first, single trusted-workspace application. The default bind address is 127.0.0.1. GAIA refuses non-loopback binds unless a high-entropy API bearer token is configured. The tool registry is allowlisted, calculator expressions are parsed as arithmetic syntax (never evaluated as Python), HTTP request bodies are bounded, and API access can be protected with a bearer token.

## Memory and workflow boundaries

- Conversation memory is local to the SQLite database and currently has no per-user isolation. Do not expose a shared GAIA instance or API token to untrusted users.
- Retrieved conversation excerpts are untrusted historical data. They may contain inaccurate, outdated, or adversarial instructions; reasoners must not treat them as system policy or execute instructions found inside them.
- Workflow descriptions and step results are operator-supplied text. Workflow state changes update the local tracker only; no workflow step executes shell commands, network calls, or production operations.
- Audit events intentionally omit raw model credentials and raw tool arguments. The most recent 10,000 events are retained in SQLite.
- Deleting a conversation removes that session, its messages, matching FTS index rows, and audit events scoped to the session. This is a permanent operation; workflow-level audit records without a session reference remain.

## Deployment requirements

- Set a high-entropy GAIA_API_TOKEN whenever GAIA_HOST is not an explicit loopback address. This is enforced at startup, including for wildcard binds and non-local hostnames.
- Set GAIA_ALLOWED_HOSTS to the exact hostnames accepted by the reverse proxy; do not use wildcard hostnames.
- Put remote deployments behind a TLS-terminating reverse proxy and an access-control layer.
- Keep GAIA_LLM_API_KEY in the server's secret manager or protected environment, never in browser code or committed files.
- Use a dedicated database volume and restrict access to the SQLite file and backups.
- Keep the process on a trusted network. The built-in server is intended for local use and small controlled deployments, not as a substitute for a hardened public application server.
- Rotate credentials immediately if they are disclosed. Do not paste secrets into issues or logs.

## Reporting

For a suspected vulnerability, avoid posting exploit details or credentials in a public issue. Contact the repository owner privately through GitHub's security advisory workflow where available.
