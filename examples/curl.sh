#!/usr/bin/env bash
# Minimal curl example for the xAI Grok API.
set -euo pipefail

: "${XAI_API_KEY:?XAI_API_KEY is not set. Run: export XAI_API_KEY=\"xai-...\"}"

MODEL="${MODEL:-grok-4}"
PROMPT="${1:-Hello from the Grok quickstart!}"

# Build the JSON body with python3 so the prompt is escaped correctly.
BODY=$(python3 - "$MODEL" "$PROMPT" <<'PY'
import json
import sys

model, prompt = sys.argv[1], sys.argv[2]
print(json.dumps({
    "model": model,
    "messages": [{"role": "user", "content": prompt}],
}))
PY
)

# Add "stream": true to the body and -N to curl to consume server-sent events.
curl -sS https://api.x.ai/v1/chat/completions \
  -H "Authorization: Bearer ${XAI_API_KEY}" \
  -H "Content-Type: application/json" \
  -d "${BODY}"

echo
