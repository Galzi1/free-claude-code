"""API layer for Claude Code Proxy."""

from core.patch import apply_pydantic_314_patch

apply_pydantic_314_patch()

from .app import create_app
from .models import (
    MessagesRequest,
    MessagesResponse,
    TokenCountRequest,
    TokenCountResponse,
)

__all__ = [
    "MessagesRequest",
    "MessagesResponse",
    "TokenCountRequest",
    "TokenCountResponse",
    "create_app",
]
