# Security policy

## Supported baseline

GAIA is a local-first application. The default bind address is `127.0.0.1`, the tool registry is allowlisted, calculator expressions are parsed as arithmetic syntax (never evaluated as Python), HTTP request bodies are bounded, and API access can be protected with a bearer token.

## Deployment requirements

- Set a high-entropy `GAIA_API_TOKEN` before exposing the API to another machine or network.
- Set `GAIA_ALLOWED_HOSTS` to the exact hostnames accepted by the reverse proxy; do not use wildcard hostnames.
- Put remote deployments behind a TLS-terminating reverse proxy and an access-control layer.
- Keep `GAIA_LLM_API_KEY` in the server's secret manager or protected environment, never in browser code or committed files.
- Use a dedicated database volume and restrict access to the SQLite file and backups.
- Keep the process on a trusted network. The built-in server is intended for local use and small controlled deployments, not as a substitute for a hardened production application server.
- Rotate credentials immediately if they are disclosed. Do not paste secrets into issues or logs.

## Reporting

For a suspected vulnerability, avoid posting exploit details or credentials in a public issue. Contact the repository owner privately through GitHub's security advisory workflow where available.
