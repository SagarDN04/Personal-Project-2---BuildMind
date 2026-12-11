"""Application settings, server-side actor context, logging, and structured exceptions."""

from __future__ import annotations

import json
import logging
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
_API_ENV = Path(__file__).resolve().parents[1] / ".env"

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)


class Settings(BaseSettings):
    """BuildMind backend settings loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=[str(_ROOT_ENV), str(_API_ENV)],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="BuildMind", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=False, alias="APP_DEBUG")

    api_host: str = Field(default="127.0.0.1", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    frontend_url: str = Field(default="http://127.0.0.1:5173", alias="FRONTEND_URL")

    database_url: str = Field(
        default="postgresql+psycopg://buildmind:buildmind_dev@127.0.0.1:5434/buildmind",
        alias="DATABASE_URL",
    )
    dev_actor_id: str = Field(default="dev-architect", alias="DEV_ACTOR_ID")
    max_request_bytes: int = 2_097_152


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


# --- Structured Exceptions ---


class BuildMindError(Exception):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(BuildMindError):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(code=code, message=message, status_code=404, details=details)


class ConflictError(BuildMindError):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(code=code, message=message, status_code=409, details=details)


class ValidationDomainError(BuildMindError):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(code=code, message=message, status_code=422, details=details)


class AuthorizationError(BuildMindError):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(code=code, message=message, status_code=403, details=details)


# --- Server-Side Actor Context (never trust client-supplied identity) ---

ActorRole = Literal["owner", "editor", "reviewer", "viewer", "admin"]


@dataclass(frozen=True)
class ActorContext:
    actor_id: str
    role: ActorRole
    auth_mode: str


def get_current_actor(settings: Settings = Depends(get_settings)) -> ActorContext:
    """Resolve authenticated actor on the server. Full JWT/RBAC arrives in Phase 7."""
    if settings.app_env in {"development", "test"}:
        return ActorContext(
            actor_id=settings.dev_actor_id,
            role="owner",
            auth_mode="phase0_dev_context",
        )
    raise AuthorizationError(
        code="AUTHENTICATION_REQUIRED",
        message="Authenticated session is required outside development mode.",
    )


def require_editor_role(actor: ActorContext) -> None:
    if actor.role not in {"owner", "editor", "admin"}:
        raise AuthorizationError(
            code="INSUFFICIENT_PERMISSIONS",
            message=f"Role '{actor.role}' is not permitted to mutate projects.",
            details={"role": actor.role},
        )


# --- Structured Logging ---


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "requestId": request_id_var.get(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(debug: bool = False) -> None:
    root = logging.getLogger("buildmind")
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        root.addHandler(handler)
    root.propagate = False
