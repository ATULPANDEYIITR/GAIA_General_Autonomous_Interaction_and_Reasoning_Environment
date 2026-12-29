"""Same-origin HTTP API, static dashboard, request controls, and workflow routes."""
from __future__ import annotations

import hmac
import json
import logging
import mimetypes
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from . import __version__
from .agent import Agent, build_plan
from .config import Settings
from .tools import ToolRegistry
from .workflow import WorkflowError

LOGGER = logging.getLogger("gaia.http")
STATIC_ROOT = Path(__file__).resolve().parents[2] / "web" / "static"


class GaiaHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], handler: type[BaseHTTPRequestHandler], settings: Settings, agent: Agent) -> None:
        super().__init__(address, handler)
        self.settings = settings
        self.agent = agent
        self.tool_registry = ToolRegistry()
        self._rate_lock = threading.Lock()
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow_request(self, client: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.settings.rate_window_seconds
        with self._rate_lock:
            bucket = self._requests[client]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.settings.rate_limit:
                return False
            bucket.append(now)
            if len(self._requests) > 2_000:
                self._requests = defaultdict(deque, {
                    key: values for key, values in self._requests.items()
                    if values and values[-1] >= cutoff
                })
            return True


class GaiaRequestHandler(BaseHTTPRequestHandler):
    server: GaiaHTTPServer
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        if not self._validate_host():
            return
        parsed = urlsplit(self.path)
        path = unquote(parsed.path)
        if path == "/":
            self._serve_static("index.html")
            return
        if path in {"/assets/app.css", "/assets/app.js", "/assets/theme.css"}:
            self._serve_static(path.rsplit("/", 1)[1])
            return
        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "gaia", "version": __version__})
            return
        if path == "/api/health/ready":
            ready = self.server.agent.store.health_check()
            status = 200 if ready else 503
            label = "ready" if ready else "not_ready"
            self._send_json(status, {
                "status": label,
                "service": "gaia",
                "checks": {"database": "ok" if ready else "error"},
            })
            return
        if not path.startswith("/api/"):
            self._send_json(404, {"error": "Resource not found"})
            return
        if not self._authorize() or not self._rate_limit():
            return
        try:
            if path == "/api/overview":
                self._send_json(200, {**self.server.agent.store.overview(), "mode": self.server.agent.mode})
            elif path == "/api/sessions":
                sessions = self.server.agent.store.list_sessions(30)
                self._send_json(200, {"sessions": [self._object(item) for item in sessions]})
            elif path == "/api/audit":
                limit = self._query_limit(parse_qs(parsed.query))
                self._send_json(200, {"events": self.server.agent.store.list_audit_events(limit)})
            elif path == "/api/memory/search":
                parameters = parse_qs(parsed.query)
                query = parameters.get("q", [""])[0].strip()
                if len(query) > 240:
                    raise ValueError("Memory search query must be 240 characters or fewer")
                limit = self._query_limit(parameters, default=5, maximum=10)
                results = self.server.agent.store.search_memory(query, limit=limit)
                self._send_json(200, {"query": query, "results": results})
            elif path == "/api/workflows":
                self._send_json(200, {"workflows": self.server.agent.workflows.list(30)})
            elif path.startswith("/api/workflows/"):
                workflow_id = path.removeprefix("/api/workflows/")
                if "/" in workflow_id:
                    self._send_json(404, {"error": "Resource not found"})
                    return
                workflow = self.server.agent.workflows.get(workflow_id)
                self._send_json(200, {"workflow": workflow}) if workflow else self._send_json(404, {"error": "Workflow not found"})
            elif path.startswith("/api/sessions/"):
                session_id = path.removeprefix("/api/sessions/")
                if "/" in session_id:
                    self._send_json(404, {"error": "Resource not found"})
                    return
                result = self.server.agent.get_session(session_id)
                if result is None:
                    self._send_json(404, {"error": "Session not found"})
                else:
                    self._send_json(200, result)
            else:
                self._send_json(404, {"error": "Resource not found"})
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except Exception:
            LOGGER.exception("GET request failed")
            self._send_json(500, {"error": "Internal server error"})

    def do_POST(self) -> None:
        if not self._validate_host():
            return
        path = unquote(urlsplit(self.path).path)
        if not path.startswith("/api/"):
            self._send_json(404, {"error": "Resource not found"})
            return
        if not self._authorize() or not self._rate_limit():
            return
        try:
            payload = self._read_json()
            if path == "/api/sessions":
                self._send_json(201, {"session": self.server.agent.create_session()})
                return
            if path.startswith("/api/sessions/") and path.endswith("/messages"):
                session_id = path.removeprefix("/api/sessions/").removesuffix("/messages").strip("/")
                result = self.server.agent.send_message(session_id, payload.get("message", ""))
                self._send_json(201, result)
                return
            if path == "/api/workflows/from-message":
                message = payload.get("message", "")
                plan = build_plan(message) if isinstance(message, str) else []
                workflow = self.server.agent.workflows.create_from_plan(message, plan)
                self._send_json(201, {"workflow": workflow, "plan_source": "local_planner"})
                return
            if path == "/api/workflows":
                workflow = self.server.agent.workflows.create(
                    payload.get("title", ""),
                    payload.get("description", ""),
                    payload.get("steps", []),
                )
                self._send_json(201, {"workflow": workflow})
                return
            parts = path.strip("/").split("/")
            if len(parts) == 5 and parts[0:2] == ["api", "workflows"] and parts[3] == "steps":
                workflow = self.server.agent.workflows.transition(
                    parts[2], parts[4], payload.get("status", ""), payload.get("result", "")
                )
                self._send_json(200, {"workflow": workflow})
                return
            if path == "/api/tools/calculator":
                self._send_json(200, self.server.tool_registry.execute("calculator", {"expression": payload.get("expression")}))
                return
            if path == "/api/tools/get_current_time":
                self._send_json(200, self.server.tool_registry.execute("get_current_time", {}))
                return
            self._send_json(404, {"error": "Resource not found"})
        except WorkflowError as exc:
            self._send_json(400, {"error": str(exc)})
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except KeyError as exc:
            self._send_json(404, {"error": str(exc).strip("'") or "Resource not found"})
        except RuntimeError as exc:
            self._send_json(502, {"error": str(exc)})
        except Exception:
            LOGGER.exception("POST request failed")
            self._send_json(500, {"error": "Internal server error"})

    def do_DELETE(self) -> None:
        if not self._validate_host():
            return
        path = unquote(urlsplit(self.path).path)
        if not path.startswith("/api/"):
            self._send_json(404, {"error": "Resource not found"})
            return
        if not self._authorize() or not self._rate_limit():
            return
        prefix = "/api/sessions/"
        if not path.startswith(prefix):
            self._send_json(404, {"error": "Resource not found"})
            return
        session_id = path.removeprefix(prefix)
        if not session_id or "/" in session_id:
            self._send_json(404, {"error": "Resource not found"})
            return
        try:
            deleted = self.server.agent.store.delete_session(session_id)
        except Exception:
            LOGGER.exception("DELETE session request failed")
            self._send_json(500, {"error": "Internal server error"})
            return
        if not deleted:
            self._send_json(404, {"error": "Session not found"})
            return
        self._send_json(200, {"deleted": True, "session_id": session_id})

    def _validate_host(self) -> bool:
        raw_host = self.headers.get("Host", "")
        try:
            hostname = urlsplit(f"//{raw_host}").hostname
        except ValueError:
            hostname = None
        allowed = {item.lower().strip(".") for item in self.server.settings.allowed_hosts}
        if hostname and hostname.lower().strip(".") in allowed:
            return True
        self._send_json(400, {"error": "Host header is not allowed"})
        return False

    def _authorize(self) -> bool:
        expected = self.server.settings.api_token
        if not expected:
            return True
        supplied = self.headers.get("Authorization", "")
        candidate = supplied[7:] if supplied.startswith("Bearer ") else ""
        if not hmac.compare_digest(candidate, expected):
            self._send_json(401, {"error": "Authentication required"})
            return False
        return True

    def _rate_limit(self) -> bool:
        client = self.client_address[0] if self.client_address else "unknown"
        if not self.server.allow_request(client):
            self._send_json(429, {"error": "Rate limit exceeded. Retry shortly."})
            return False
        return True

    def _read_json(self) -> dict[str, Any]:
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise ValueError("Content-Type must be application/json")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Content-Length is invalid") from exc
        if length < 0 or length > self.server.settings.max_body_bytes:
            raise ValueError("Request body is too large")
        if length == 0:
            return {}
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Request body must be valid UTF-8 JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object")
        return payload

    @staticmethod
    def _query_limit(parameters: dict[str, list[str]], default: int = 20, maximum: int = 100) -> int:
        raw = parameters.get("limit", [str(default)])[0]
        try:
            value = int(raw)
        except ValueError as exc:
            raise ValueError("Limit must be an integer") from exc
        if not 1 <= value <= maximum:
            raise ValueError(f"Limit must be between 1 and {maximum}")
        return value

    def _serve_static(self, filename: str) -> None:
        if filename not in {"index.html", "app.css", "app.js", "theme.css"}:
            self._send_json(404, {"error": "Resource not found"})
            return
        try:
            content = (STATIC_ROOT / filename).read_bytes()
        except OSError:
            self._send_json(503, {"error": "Dashboard assets are unavailable"})
            return
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self._security_headers()
        self.end_headers()
        self.wfile.write(content)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.end_headers()
        self.wfile.write(content)

    def _security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("X-Permitted-Cross-Domain-Policies", "none")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        )

    @staticmethod
    def _object(item: Any) -> dict[str, Any]:
        return {field: getattr(item, field) for field in item.__dataclass_fields__}

    def log_message(self, format_string: str, *args: Any) -> None:
        LOGGER.info("%s - %s", self.client_address[0], format_string % args)


def create_server(settings: Settings, agent: Agent) -> GaiaHTTPServer:
    return GaiaHTTPServer((settings.host, settings.port), GaiaRequestHandler, settings, agent)
