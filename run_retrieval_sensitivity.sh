#!/usr/bin/env bash
# run_retrieval_sensitivity.sh — Reviewer 4 / Comment 3 (retrieval-only).
# No LLM is used; only the embedding model (nomic-embed-text) via Ollama.
set -euo pipefail

command -v ollama >/dev/null 2>&1 || { echo "ERROR: ollama not found"; exit 1; }
curl -sf http://localhost:11434/api/tags >/dev/null 2>&1 \
  || { echo "ERROR: ollama server not running (ollama serve)"; exit 1; }
ollama list | grep -q "nomic-embed-text" \
  || { echo "ERROR: nomic-embed-text missing -> ollama pull nomic-embed-text"; exit 1; }

python3 run_retrieval_sensitivity.py "$@"