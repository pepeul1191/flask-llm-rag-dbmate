#!/usr/bin/env bash
# run_execution_feedback.sh — Reviewer 4 / Comment 1.
# Sandbox execution uses in-memory SQLite: no database server needed.
set -euo pipefail

EF_MODEL="${EF_MODEL:-llama3.2}"

command -v ollama >/dev/null 2>&1 || { echo "ERROR: ollama not found"; exit 1; }
curl -sf http://localhost:11434/api/tags >/dev/null 2>&1 \
  || { echo "ERROR: ollama server not running (ollama serve)"; exit 1; }
ollama list | grep -q "nomic-embed-text" \
  || { echo "ERROR: nomic-embed-text missing -> ollama pull nomic-embed-text"; exit 1; }
ollama list | grep -q "$EF_MODEL" \
  || { echo "ERROR: model '$EF_MODEL' not pulled -> ollama pull $EF_MODEL"; exit 1; }

python3 -c "import ai.main, sqlite3" 2>/dev/null \
  || { echo "ERROR: 'import ai.main' failed — run from the repo root with the pinned venv active"; exit 1; }

python3 run_execution_feedback.py
python3 run_execution_feedback.py --consolidate