#!/usr/bin/env bash
# run_context_arms.sh — Reviewer 4 / Comment 3 (end-to-end arms).
# Preflight, run, consolidate.
set -euo pipefail

FC_MODEL="${FC_MODEL:-llama3.2}"

command -v ollama >/dev/null 2>&1 || { echo "ERROR: ollama not found"; exit 1; }
curl -sf http://localhost:11434/api/tags >/dev/null 2>&1 \
  || { echo "ERROR: ollama server not running (ollama serve)"; exit 1; }
ollama list | grep -q "nomic-embed-text" \
  || { echo "ERROR: nomic-embed-text missing -> ollama pull nomic-embed-text"; exit 1; }
ollama list | grep -q "$FC_MODEL" \
  || { echo "ERROR: model '$FC_MODEL' not pulled -> ollama pull $FC_MODEL"; exit 1; }

python3 -c "import ai.main" 2>/dev/null \
  || { echo "ERROR: 'import ai.main' failed — run from the repo root with the pinned venv active"; exit 1; }

python3 run_context_arms.py
python3 run_context_arms.py --consolidate