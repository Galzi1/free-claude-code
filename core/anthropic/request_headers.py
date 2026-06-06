"""Helpers for forwarding safe Claude Code request headers upstream."""

from __future__ import annotations

from collections.abc import Mapping

_FORWARDED_HEADER_NAMES = (
    "anthropic-version",
    "anthropic-beta",
    "x-claude-code-session-id",
    "x-claude-code-agent-id",
    "x-claude-code-parent-agent-id",
)


def extract_forwardable_request_headers(
    headers: Mapping[str, str],
) -> dict[str, str]:
    """Return only the upstream headers that are safe and useful to forward."""
    forwarded: dict[str, str] = {}
    for key in _FORWARDED_HEADER_NAMES:
        value = headers.get(key)
        if value:
            forwarded[key] = value
    return forwarded

