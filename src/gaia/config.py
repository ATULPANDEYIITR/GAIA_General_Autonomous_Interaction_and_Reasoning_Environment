"""Environment-backed configuration for GAIA."""
from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


class ConfigurationError(ValueError):
    """Raised when an environment setting is invalid."""


def _positive_int(name: str, default: int, *, minimum: int = 1, maximum: int = 1_000_000) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ConfigurationError(f"{name} must be between {minimum} and {maximum}")
    return value


def _is_loopback_host(host: str) -> bool:
    """Return True only for explicit localhost or an IP loopback address."""
    normalized = host.strip().lower().rstrip(".")
    if normalized in {"localhost", "localhost.localdomain"}:
        return True
    if normalized.startswith("[") and normalized.endswith("]"):
        normalized = normalized[1:-1]
    try:
        return ipaddress.ip_address(normalized.split("%", 1)[0]).is_loopback
    except ValueError:
        # Hostnames other than localhost are treated as network-facing. This
        # intentionally fails closed rather than attempting DNS resolution.
        return False


@dataclass(frozen=True, slots=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8000
    database_path: Path = Path("data/gaia.sqlite3")
    api_token: str = ""
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1", "::1")
    model: str = ""
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    request_timeout: int = 45
    max_history: int = 24
    max_body_bytes: int = 32_768
    rate_limit: int = 90
    rate_window_seconds: int = 60
    audit_retention: int = 10_000

    @property
    def remote_enabled(self) -> bool:
        return bool(self.api_key and self.model)

    @classmethod
    def from_env(cls) -> "Settings":
        host = os.getenv("GAIA_HOST", "127.0.0.1").strip() or "127.0.0.1"
        port = _positive_int("GAIA_PORT", 8000, maximum=65535)
        database_path = Path(os.getenv("GAIA_DATABASE_PATH", "data/gaia.sqlite3")).expanduser()
        api_token = os.getenv("GAIA_API_TOKEN", "").strip()
        allowed_hosts = tuple(
            item.strip().lower().strip(".")
            for item in os.getenv("GAIA_ALLOWED_HOSTS", "localhost,127.0.0.1,::1").split(",")
            if item.strip()
        )
        if not allowed_hosts:
            raise ConfigurationError("GAIA_ALLOWED_HOSTS must contain at least one hostname")
        if api_token and len(api_token) < 24:
            raise ConfigurationError("GAIA_API_TOKEN must contain at least 24 characters")
        if not api_token and not _is_loopback_host(host):
            raise ConfigurationError(
                "GAIA_API_TOKEN is required when GAIA_HOST is not a loopback address"
            )

        model = os.getenv("GAIA_LLM_MODEL", "").strip()
        base_url = os.getenv("GAIA_LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
        api_key = os.getenv("GAIA_LLM_API_KEY", "").strip()
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ConfigurationError("GAIA_LLM_BASE_URL must be an HTTP(S) URL without embedded credentials")
        if any(char in api_key for char in "\r\n"):
            raise ConfigurationError("GAIA_LLM_API_KEY contains invalid characters")
        if bool(api_key) != bool(model):
            raise ConfigurationError("Set both GAIA_LLM_API_KEY and GAIA_LLM_MODEL to enable a remote model")
        return cls(
            host=host,
            port=port,
            database_path=database_path,
            api_token=api_token,
            allowed_hosts=allowed_hosts,
            model=model,
            base_url=base_url,
            api_key=api_key,
            request_timeout=_positive_int("GAIA_REQUEST_TIMEOUT", 45, maximum=300),
            max_history=_positive_int("GAIA_MAX_HISTORY", 24, minimum=2, maximum=100),
            max_body_bytes=_positive_int("GAIA_MAX_BODY_BYTES", 32_768, minimum=1_024, maximum=1_048_576),
            rate_limit=_positive_int("GAIA_RATE_LIMIT", 90, maximum=10_000),
            rate_window_seconds=_positive_int("GAIA_RATE_WINDOW_SECONDS", 60, maximum=3_600),
            audit_retention=_positive_int("GAIA_AUDIT_RETENTION", 10_000, minimum=100, maximum=1_000_000),
        )
