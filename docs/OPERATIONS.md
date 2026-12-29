# GAIA operational runbook

This runbook covers the local-first single-workspace deployment. It does not make GAIA a multi-tenant service or replace a TLS reverse proxy.

## 1. Configure the API token

Copy the example file and generate a high-entropy token:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Put the generated value in `.env` as `GAIA_API_TOKEN`. Docker Compose fails before startup when the value is missing. GAIA also refuses to start when `GAIA_HOST` is not an explicit loopback address and no valid token is configured.

Keep `GAIA_HOST=127.0.0.1` for local operation. For a reverse-proxy deployment, set the exact accepted hostnames in `GAIA_ALLOWED_HOSTS`, terminate TLS at the proxy, and restrict proxy access to the GAIA service.

## 2. Start and verify

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f gaia
```

The service exposes two public health checks:

- `GET /api/health` is a liveness check. It confirms that the HTTP process is responding.
- `GET /api/health/ready` is a readiness check. It runs SQLite `quick_check(1)` and returns HTTP 503 if the database cannot be read or fails the quick integrity check.

Dockerfile and Compose health checks use the readiness endpoint. These responses contain no tokens, provider settings, or database contents.

## 3. Delete a conversation

Deletion requires the bearer token whenever `GAIA_API_TOKEN` is configured:

```bash
curl --request DELETE \
  --header "Authorization: Bearer $GAIA_API_TOKEN" \
  "http://127.0.0.1:8000/api/sessions/SESSION_UUID"
```

A successful response is:

```json
{"deleted": true, "session_id": "SESSION_UUID"}
```

Deletion is permanent. It removes the session, cascades to its messages, invokes the FTS delete trigger for indexed content, and removes audit events associated with that session. Global workflow audit events are not deleted.

The dashboard exposes the same operation beside each conversation and requires explicit confirmation.

## 4. Back up SQLite safely

Do not copy a live SQLite database file with ordinary file-copy tools. Use SQLite's online backup API. For the default Compose container:

```bash
docker exec gaia python -c "import sqlite3; src=sqlite3.connect('/app/data/gaia.sqlite3'); dst=sqlite3.connect('/app/data/gaia-backup.sqlite3'); src.backup(dst); dst.close(); src.close()"
docker cp gaia:/app/data/gaia-backup.sqlite3 ./gaia-backup.sqlite3
```

Store backups outside the running host and protect them as sensitive conversation data. To restore, stop GAIA, preserve the current database separately, replace the database in the persistent volume with a verified backup, and start GAIA again. Confirm `/api/health/ready` reports ready before returning the service to use.

## 5. Current operating boundaries

- GAIA remains a single trusted workspace. It does not isolate sessions or memory by user identity.
- Rate limiting is in-memory and process-local. Multiple replicas require a shared abuse-control layer.
- Workflow steps remain operator-managed tracking records; they do not execute shell commands or external operations.
- Database readiness is not a substitute for tested backups, TLS, access control, or disaster-recovery exercises.


## 6. Audit-event retention

Set `GAIA_AUDIT_RETENTION` to control how many of the newest audit events remain in SQLite. The default is 10,000 events. Valid values are 100 through 1,000,000. When a new event is written, rows older than the configured newest-event window are deleted in the same transaction.

Set the value in `.env` before starting Compose:

```dotenv
GAIA_AUDIT_RETENTION=10000
```

This is a count-based retention policy, not a time-based compliance archive. Export records required by a formal retention schedule before they age out. The setting is read at process start; restart GAIA after changing it.
