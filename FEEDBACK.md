# Developer Feedback for the xAI / Grok Team

This document collects practical developer-experience (DX) notes gathered while building `grok-quickstart`, `grok-diff`, and `grok-eval` around the xAI Grok API.

## 1. `/v1/responses` vs. `/v1/chat/completions` Migration DX

- **Why builders still default to `/chat/completions`**: Most existing Python/Node snippets and tutorials start with OpenAI-compatible `/chat/completions`, so builders often miss `/v1/responses` benefits (encrypted reasoning continuity across multi-turn tool calls, `previous_response_id`, and `text.format` structured schemas).
- **Suggestion**: Provide a concise side-by-side migration cheat sheet in `docs.x.ai` showing exact payload diffs (`messages` -> `input`, `system` -> `instructions`, `response_format` -> `text.format`) and a minimal `curl` + zero-SDK `requests` example alongside official SDK snippets.

## 2. Structured Outputs (`json_schema` with `strict: true`)

- **What works well**: Strict JSON schema enforcement dramatically reduces post-processing glue in CLI tools like code reviewers (`grok-diff`) and regression suites (`grok-eval`).
- **Friction point**: Builders frequently hit schema rejection errors when mixing JSON Schema Draft-07 habits (e.g., forgetting `"additionalProperties": false` on nested objects or optional fields).
- **Suggestion**: Return the exact offending JSON pointer path and rule in `400` error responses so developers can fix schema definitions without trial and error.

## 3. Streaming SSE Ergonomics & Latency Benchmarking

- **TTFT & usage telemetry**: When building `grok-quickstart bench`, measuring TTFT and character throughput is straightforward from SSE chunks, while token-level throughput requires final usage metadata in the stream.
- **Suggestion**: Document clearly across both `/v1/chat/completions` (`stream_options: {"include_usage": true}`) and `/v1/responses` streaming events where final input/output/reasoning token counts appear so lightweight clients can log cost and tokens/sec consistently.

## 4. Rate Limits & Transient Retry Guidance

- **What builders implement**: Client-side exponential backoff honoring `Retry-After` on HTTP `429` and transient `5xx` responses.
- **Suggestion**: Ensure `Retry-After` (or `x-ratelimit-reset-*` headers) are consistently populated on `429` responses and documented with recommended client retry defaults.

## 5. Planned Next Steps for This Toolkit

- Streaming support for `/v1/responses` SSE event types in `grok-quickstart`.
- Multi-step tool execution loop helper in `examples/tool_calling.py`.
- Reproducible latency & schema-adherence benchmarks across Grok model releases via `grok-eval`.
