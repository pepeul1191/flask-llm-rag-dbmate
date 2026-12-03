#!/usr/bin/env bash
# run_token_sweep.sh — Reviewer 4 / C8: prompt-token sweep, one process
# per model (the harness reads OLLAMA_MODEL at import time).
#
# Default models: the four original models + the 7B scale reference.
# Fast: each call generates a single token (num_predict=1).
set -euo pipefail
cd "$(dirname "$0")"

MODELS=(
  "llama3.2"
  "qwen2.5:3b"
  "gemma2:2b"
  "deepseek-r1:1.5b-qwen-distill-q8_0"
  "qwen2.5:7b"
)

if ! curl -sf http://localhost:11434/api/tags >/dev/null; then
  echo "ERROR: Ollama is not running (start it with: ollama serve)" >&2
  exit 1
fi

AVAILABLE="$(ollama list | awk 'NR>1{print $1}')"

for M in "${MODELS[@]}"; do
  if ! grep -qx "$M" <<<"$AVAILABLE" && ! grep -qx "$M:latest" <<<"$AVAILABLE"; then
    echo "WARN: '$M' not in ollama list; skipping (pull it to include it)."
    continue
  fi
  echo
  echo "================  $M  ================"
  OLLAMA_MODEL="$M" python3 run_token_sweep.py
done

echo
echo "Sweep complete -> docs/token_sweep.csv"
column -s, -t docs/token_sweep.csv 2>/dev/null || cat docs/token_sweep.csv