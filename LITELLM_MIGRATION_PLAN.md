# LiteLLM Proxy Upstream Migration: Continuation Plan

## 1. Executive Summary
This document provides a highly technical, granular plan to complete the migration of `free-claude-code` to version `2.0.0`, routing all upstream chat traffic exclusively through **LiteLLM Proxy**. 

By analyzing the session logs, the original `PLAN.md`, and the currently uncommitted changes, we identified that the previous run made significant progress in implementing the core API and provider seams, but concluded prior to cleaning up direct chat providers, adding unit/smoke tests, and resolving key type-checking/runtime regressions that are currently causing 36 test failures.

---

## 2. Current State & Progress

### 2.1 Completed (Uncommitted Changes)
- **LiteLLM Provider Base**: Added `providers/litellm/__init__.py` and `providers/litellm/client.py` containing `LiteLLMProvider` which handles native Anthropic messages and implements upstream `count_tokens` delegation via `/messages/count_tokens`.
- **API Header Forwarding**: Implemented `core/anthropic/request_headers.py` to allowlist and extract `anthropic-version`, `anthropic-beta`, and session headers (`x-claude-code-*`).
- **Routing & Service Seams**: Wired `upstream_headers` extraction into `api/routes.py` and propagated them to `api/services.py` to be set as a private attribute on request objects.
- **Admin Configuration**: Updated `api/admin_config.py` with settings for `LITELLM_PROXY_API_KEY` and `LITELLM_PROXY_BASE_URL` with validation for empty URLs.
- **Provider Registry**: Integrated `_create_litellm` in `providers/registry.py` and updated settings defaults to use `litellm/claude-code-sonnet`.

### 2.2 Pending Tasks
- **Obsolete Provider Cleanup**: Delete legacy direct chat providers (Gemini, DeepSeek, Mistral, OpenAI, etc.) and `providers/openai_compat.py`.
- **LiteLLM Config Example**: Create `examples/litellm_config.example.yaml` showing optimal proxy routing and model aliases.
- **Documentation & Smoke Configs**: Update `.env.example`, `README.md`, and smoke tests to reference LiteLLM setup instead of direct providers.
- **Package Versioning**: Bump pyproject.toml version to `2.0.0` and regenerate `uv.lock`.
- **Testing**: Add `tests/providers/test_litellm.py`, `tests/api/test_upstream_header_forwarding.py`, and `tests/api/test_litellm_count_tokens.py`.

---

## 3. Critical Regressions & Fixes (Found via Diagnostics)
Running `uv run ruff check`, `uv run ty check`, and `uv run pytest` revealed 3 critical regressions introduced by the partial changes. These must be fixed first:

### 3.1 Method Signature Mismatch in `_request_headers`
- **Problem**: `AnthropicMessagesTransport._request_headers` was changed to accept a `request` argument:
  `def _request_headers(self, request: Any | None = None) -> dict[str, str]:`
  However, subclasses like `OllamaProvider` (and test class mocks like `NativeProvider` in `tests/providers/test_anthropic_messages.py`) still override this method without accepting `request`. This raises a `TypeError` on every stream request.
- **Fix**: Update all subclass overrides of `_request_headers` to accept `request: Any | None = None` to satisfy Liskov Substitution and eliminate runtime TypeErrors.

### 3.2 Token Counting 503 Errors (Missing Upstream Credentials)
- **Problem**: In `api/services.py`, `count_tokens` was made `async` and now instantiates the routed provider to check if it has a delegated token counter:
  `provider = self._provider_getter(routed.resolved.provider_id)`
  This forces the initialization of the provider, which validates credentials. If credentials are missing in the environment, the endpoint immediately throws a `503 Service Unavailable` error instead of computing tokens locally.
- **Fix**: Wrap the provider resolution and delegation in a `try/except` block. If `_provider_getter` or `count_tokens` throws an error, gracefully catch it and fall back to local `_token_counter`:
  ```python
  provider_tokens = None
  try:
      provider = self._provider_getter(routed.resolved.provider_id)
      provider_tokens = await provider.count_tokens(routed.request)
  except Exception:
      logger.debug("Provider delegation failed, falling back to local token counting")
  ```

### 3.3 Unawaited Coroutine in Safe Logging Tests
- **Problem**: `api/services.py` changed `count_tokens` to an `async` function. Existing unit tests in `tests/api/test_safe_logging.py` still invoke it synchronously:
  `service.count_tokens(req)`
  This results in an unawaited coroutine warning and a test failure.
- **Fix**: Change the test invocation to:
  `await service.count_tokens(req)`

---

## 4. Step-by-Step Continuation Plan

### Phase 1: Resolve Regressions & Stabilize Existing Tests
1. **Fix `_request_headers` Signature in Tests**:
   Modify `tests/providers/test_anthropic_messages.py`'s `NativeProvider._request_headers` override to accept `request: Any | None = None`.
2. **Implement Graceful Fallback in `api/services.py`**:
   Refactor `count_tokens` to catch provider instantiation/delegation exceptions, ensuring fast, local calculations remain fallback-safe.
3. **Await `count_tokens` in Tests**:
   Update `tests/api/test_safe_logging.py` to await the `count_tokens` call.
4. **Update Default Model Test Assertion**:
   Update `tests/config/test_config.py` to match the new default model `litellm/claude-code-sonnet`.
5. **Verify Stability**: Run `uv run pytest tests/providers/` and ensure all baseline tests pass.

### Phase 2: Obsolete Direct Chat Provider Removal
1. **Delete Provider Subdirectories**:
   Delete obsolete chat provider modules under `providers/` as specified in the plan:
   - `providers/openai_compat.py`
   - `providers/open_router/`, `providers/deepseek/`, `providers/mistral/`, `providers/codestral/`, `providers/gemini/`, `providers/groq/`, `providers/cerebras/`, `providers/opencode/`, `providers/fireworks/`, `providers/kimi/`, `providers/wafer/`, `providers/zai/`, `providers/lmstudio/`, `providers/llamacpp/`, `providers/ollama/`
2. **Refactor `providers/nvidia_nim`**:
   Delete `client.py` and `request.py` (which handled chat completions). Keep `voice.py` for transcription.
3. **Delete Obsolete Tests**:
   Remove all corresponding provider-specific unit tests under `tests/providers/` (e.g. `test_open_router.py`, `test_ollama.py`, etc.).

### Phase 3: Configuration, Packaging, and Metadata
1. **Create YAML Example**:
   Write `examples/litellm_config.example.yaml` with structured configurations for Model Fallbacks, Token Limits, and Load Balancing.
2. **Update Environment Templates**:
   Remove removed provider keys from `.env.example` and add `LITELLM_PROXY_API_KEY` / `LITELLM_PROXY_BASE_URL`.
3. **Update Documentation**:
   Update `README.md` to reflect the new architecture where LiteLLM is the single gateway.
4. **Bump Version to 2.0.0**:
   Update `version = "2.0.0"` in `pyproject.toml`, then run `uv lock` to regenerate `uv.lock`.

### Phase 4: Add New Test Coverage
1. **Implement `tests/providers/test_litellm.py`**:
   Write mocked tests for `LiteLLMProvider` covering:
   - Request headers forwarding.
   - Stream/non-stream response handling.
   - Upstream token count delegation and non-200 HTTP error mapping.
2. **Implement `tests/api/test_upstream_header_forwarding.py`**:
   Verify that headers passed into FastAPI's `/v1/messages` endpoint successfully reach the provider client.
3. **Implement `tests/api/test_litellm_count_tokens.py`**:
   Verify that count-token requests delegate upstream for `litellm/*` models and gracefully compute locally for fallback scenarios.

---

## 5. Verification Pipeline
To guarantee zero-defect and confirm that the codebase complies with the `CLAUDE.md` standards:

1. **Format Code**:
   `uv run ruff format`
2. **Lint Code**:
   `uv run ruff check --fix`
3. **Type-Check Code**:
   `uv run ty check`
4. **Run Entire Test Suite**:
   `uv run pytest`
