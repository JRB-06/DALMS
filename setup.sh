#!/usr/bin/env bash
set -euo pipefail

uv venv .venv --clear
uv pip install --python .venv/bin/python -r requirements.txt
uv run --python .venv/bin/python python -m playwright install chromium
uv run --python .venv/bin/python -m dalms.database

# Linux needs Chromium's OS libraries too; this prompts for sudo.
if [ "$(uname -s)" = "Linux" ]; then
  uv run --python .venv/bin/python python -m playwright install-deps chromium \
    || echo "playwright install-deps needs sudo; run this script in a terminal." >&2
fi
