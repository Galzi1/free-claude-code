"""ASGI server entry point."""

from core.patch import apply_pydantic_314_patch

apply_pydantic_314_patch()

from api.app import create_app, create_asgi_app

app = create_asgi_app()

__all__ = ["app", "create_app"]
