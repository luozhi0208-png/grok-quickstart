# Grok Quickstart

A minimal, builder-friendly toolkit for the **xAI Grok API**: a dependency-light Python client (`requests`-only), interactive REPL, streaming TTFT benchmark CLI, and runnable examples for `/v1/responses`, function calling, and strict JSON Schema structured outputs.

> Unofficial community project, not affiliated with xAI. Grok API usage is subject to xAI's Terms of Service.

See [FEEDBACK.md](./FEEDBACK.md) for developer-experience notes and API observations shared with the xAI builder ecosystem.

## Features

- **Dual API support**:
  - `GrokClient.respond(...)` for xAI's recommended `POST /v1/responses` endpoint (structured outputs, `instructions`, `previous_response_id`, tools)
  - `GrokClient.chat(...)` / `chat_messages(...)` / `chat_raw(...)` for `POST /v1/chat/completions`
- **Resilient HTTP layer**: Typed exceptions (`GrokAuthError`, `GrokRateLimitError`, `GrokAPIError`, `GrokNetworkError`) and automatic exponential backoff honoring `Retry-After`
- **Developer CLI (`grok-quickstart`)**:
  - `chat` — one-shot prompt (`--stream`, `--responses`, `--model`, `--system`)
  - `repl` — interactive multi-turn session with `/model`, `/system`, `/clear`, `/save`
  - `bench` — measure streaming Time-To-First-Token (TTFT) and throughput across models
  - `models` — inspect available models from `GET /v1/models`
- **Offline unit tests**: Fully mocked HTTP tests (`unittest`) + GitHub Actions CI across Python 3.9–3.12

## Install

```bash
git clone https://github.com/luozhi0208-png/grok-quickstart.git
cd grok-quickstart

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .                 # installs the `grok-quickstart` CLI
```

Set your xAI API key from [console.x.ai](https://console.x.ai/):

```bash
export XAI_API_KEY="xai-..."
```

## CLI Usage

```bash
# One-shot chat (streaming)
grok-quickstart chat "Explain the xAI Responses API in 3 bullet points." --stream

# Use /v1/responses directly
grok-quickstart chat "Summarize SSE best practices." --responses

# Interactive multi-turn REPL
grok-quickstart repl --model grok-4

# Benchmark streaming TTFT & throughput
grok-quickstart bench --models grok-4 grok-3 --runs 3 --format markdown

# List available models
grok-quickstart models
```

## Python Usage

```python
from grok_quickstart import GrokClient

client = GrokClient()  # reads XAI_API_KEY, defaults to https://api.x.ai/v1

# 1. Recommended /v1/responses endpoint with strict JSON Schema
schema = {
    "type": "object",
    "properties": {"summary": {"type": "string"}},
    "required": ["summary"],
    "additionalProperties": False,
}
print(client.respond("Summarize Grok in one sentence.", json_schema=schema))

# 2. Streaming /v1/chat/completions with TTFT metrics
text, metrics = client.stream_with_metrics("Write a 4-line haiku about compilers.")
print(f"TTFT: {metrics.ttft_seconds:.3f}s | Chars: {metrics.char_count}")
```

More examples:
- `python examples/chat.py "Hello"`
- `python examples/stream_chat.py "Write a four-line poem"`
- `python examples/responses_structured.py`
- `python examples/tool_calling.py`
- `bash examples/curl.sh "Hello from curl"`

## Configuration

| Environment Variable | Description | Default |
| :--- | :--- | :--- |
| `XAI_API_KEY` | Required xAI API key | — |
| `XAI_BASE_URL` | API base URL | `https://api.x.ai/v1` |
| `GROK_MODEL` | Default model ID | `grok-4` |

## Testing

```bash
python -m unittest discover -v
```

All tests mock `requests` and run offline without network access or an API key.

## License

MIT
