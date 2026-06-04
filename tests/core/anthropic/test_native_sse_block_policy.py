"""Unit tests for shared native Anthropic SSE thinking policy / block remapping."""

from __future__ import annotations

import json

from core.anthropic.native_sse_block_policy import (
    NativeSseBlockPolicyState,
    format_native_sse_event,
    transform_native_sse_block_event,
)


def test_thinking_start_dropped_when_disabled() -> None:
    st = NativeSseBlockPolicyState()
    payload = {
        "type": "content_block_start",
        "index": 0,
        "content_block": {"type": "thinking", "thinking": ""},
    }
    ev = format_native_sse_event(
        "content_block_start",
        json.dumps(payload),
    )
    assert transform_native_sse_block_event(ev, st, thinking_enabled=False) is None


def test_thinking_delta_dropped_when_disabled() -> None:
    st = NativeSseBlockPolicyState()
    # No prior start in stream (OpenRouter-style: returns None when thinking off)
    payload = {
        "type": "content_block_delta",
        "index": 0,
        "delta": {"type": "thinking_delta", "thinking": "secret"},
    }
    ev = format_native_sse_event("content_block_delta", json.dumps(payload))
    assert transform_native_sse_block_event(ev, st, thinking_enabled=False) is None


def test_text_block_passthrough_when_thinking_disabled() -> None:
    st = NativeSseBlockPolicyState()
    payload = {
        "type": "content_block_start",
        "index": 0,
        "content_block": {"type": "text", "text": ""},
    }
    ev = format_native_sse_event("content_block_start", json.dumps(payload))
    out = transform_native_sse_block_event(ev, st, thinking_enabled=False)
    assert out is not None
    assert '"index": 0' in (out or "")


def test_interleaved_thinking_dropped_by_policy() -> None:
    """Under the new policy, thinking arriving after non-thinking starts must be dropped, 
    even if it would have been a 'reopen' under the old policy."""
    st = NativeSseBlockPolicyState()

    def run(ev: str) -> str | None:
        return transform_native_sse_block_event(ev, st, thinking_enabled=True)

    # 1. Start thinking
    out1 = run(
        format_native_sse_event(
            "content_block_start",
            json.dumps(
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "thinking", "thinking": ""},
                }
            ),
        )
    )
    assert out1 is not None and '"index": 0' in out1

    # 2. Start text (closes thinking)
    out2 = run(
        format_native_sse_event(
            "content_block_start",
            json.dumps(
                {
                    "type": "content_block_start",
                    "index": 1,
                    "content_block": {"type": "text", "text": ""},
                }
            ),
        )
    )
    assert out2 is not None
    assert "content_block_stop" in out2  # Thinking was auto-closed

    # 3. Late thinking delta (MUST be dropped)
    out3 = run(
        format_native_sse_event(
            "content_block_delta",
            json.dumps(
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "thinking_delta", "thinking": "plan"},
                }
            ),
        )
    )
    assert out3 is None


def test_thinking_normalization() -> None:
    """Verify that redacted_thinking and signature_delta are normalized to thinking 
    and their content fields (data/signature) are mapped to 'thinking'."""
    st = NativeSseBlockPolicyState()

    # 1. Normalize redacted_thinking_start
    out1 = transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_start",
            json.dumps(
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "redacted_thinking", "data": "secret_thought"},
                }
            ),
        ),
        st,
        thinking_enabled=True,
    )
    assert out1 is not None
    assert '"type": "thinking"' in out1
    assert '"thinking": "secret_thought"' in out1
    assert '"data"' not in out1

    # 2. Normalize redacted_thinking delta
    out2 = transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_delta",
            json.dumps(
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "redacted_thinking_delta", "data": "more_secrets"},
                }
            ),
        ),
        st,
        thinking_enabled=True,
    )
    assert out2 is not None
    assert '"type": "thinking_delta"' in out2
    assert '"thinking": "more_secrets"' in out2
    assert '"data"' not in out2

    # 3. Normalize signature_delta
    # Note: signature_delta usually comes in its own segment or index, but for this test
    # we'll assume it's part of the same thinking flow.
    out3 = transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_delta",
            json.dumps(
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "signature_delta", "signature": "sig_content"},
                }
            ),
        ),
        st,
        thinking_enabled=True,
    )
    assert out3 is not None
    assert '"type": "thinking_delta"' in out3
    assert '"thinking": "sig_content"' in out3
    assert '"signature"' not in out3


def test_multiple_thinking_blocks_blocked() -> None:
    """Verify that only the first thinking block is allowed."""
    st = NativeSseBlockPolicyState()

    # First thinking block
    out1 = transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_start",
            json.dumps(
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "thinking", "thinking": ""},
                }
            ),
        ),
        st,
        thinking_enabled=True,
    )
    assert out1 is not None

    # Stop first thinking
    transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_stop",
            json.dumps({"type": "content_block_stop", "index": 0}),
        ),
        st,
        thinking_enabled=True,
    )

    # Second thinking block (different upstream index)
    out2 = transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_start",
            json.dumps(
                {
                    "type": "content_block_start",
                    "index": 1,
                    "content_block": {"type": "thinking", "thinking": ""},
                }
            ),
        ),
        st,
        thinking_enabled=True,
    )
    assert out2 is None


def test_startless_text_delta_synthesizes_start_when_thinking_disabled() -> None:
    """Startless text deltas must not be dropped when thinking is disabled (OpenRouter)."""
    st = NativeSseBlockPolicyState()
    payload = {
        "type": "content_block_delta",
        "index": 0,
        "delta": {"type": "text_delta", "text": "Hello"},
    }
    ev = format_native_sse_event("content_block_delta", json.dumps(payload))
    out = transform_native_sse_block_event(ev, st, thinking_enabled=False)
    assert out is not None
    assert "content_block_start" in (out or "")
    assert "Hello" in (out or "")
    assert "text_delta" in (out or "")


def test_message_stop_closes_open_blocks() -> None:
    """Verify that message_stop synthetically closes any open content blocks."""
    st = NativeSseBlockPolicyState()

    # 1. Start thinking
    transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_start",
            json.dumps(
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "thinking", "thinking": ""},
                }
            ),
        ),
        st,
        thinking_enabled=True,
    )
    assert len(st.by_upstream) == 1
    assert st.by_upstream[0].open

    # 2. Emit message_stop
    out = transform_native_sse_block_event(
        format_native_sse_event("message_stop", "{}"),
        st,
        thinking_enabled=True,
    )

    assert out is not None
    assert "content_block_stop" in out
    assert "message_stop" in out
    assert '"index": 0' in out
    assert not st.by_upstream[0].open


def test_message_stop_injects_text_if_only_thinking_sent() -> None:
    """Verify that a minimal text block is injected if only thinking was sent before message_stop."""
    st = NativeSseBlockPolicyState()

    # 1. Start thinking
    transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_start",
            json.dumps(
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "thinking", "thinking": ""},
                }
            ),
        ),
        st,
        thinking_enabled=True,
    )
    # Stop it normally
    transform_native_sse_block_event(
        format_native_sse_event(
            "content_block_stop",
            json.dumps({"type": "content_block_stop", "index": 0}),
        ),
        st,
        thinking_enabled=True,
    )

    assert st.has_started_thinking
    assert not st.has_started_non_thinking

    # 2. Emit message_stop
    out = transform_native_sse_block_event(
        format_native_sse_event("message_stop", "{}"),
        st,
        thinking_enabled=True,
    )

    assert out is not None
    assert "content_block_start" in out
    assert '"type": "text"' in out
    assert "text_delta" in out
    assert '"text": " "' in out
    assert "content_block_stop" in out
    assert "message_stop" in out
    assert st.has_started_non_thinking
