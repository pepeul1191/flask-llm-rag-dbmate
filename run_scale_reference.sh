#!/usr/bin/env bash
# run_scale_reference.sh — Reviewer 4 / C8: scale-reference arm.
#
# Default: qwen2.5:7b (q4) over 3 modes x 5 schemas x 3 reps, postgres.
# Hosted reference: SCALE_PROVIDER=gemini GOOGLE_API_KEY=... ./run_scale_reference.sh
#
# Resume: safe to re-run; existing JSONs are skipped, failed configs retried.
set -euo pipefail
cd "$(dirname "$0")"

PROVIDER="${SCALE_PROVIDER:-ollama}"
MODEL="${SCALE_MODEL:-qwen2.5:7b}"

if [[ "$PROVIDER" == "ollama" ]]; then
  echo "== Preflight: Ollama model '$MODEL' =="
  if ! curl -sf http://localhost:11434/api/tags >/dev/null; then
    echo "ERROR: Ollama is not running (start it with: ollama serve)" >&2
    exit 1
  fi
  if ollama list | awk 'NR>1{print $1}' | grep -qx "$MODEL"; then
    :
  elif ollama list | awk 'NR>1{print $1}' | grep -qx "$MODEL:latest"; then
    :
  else
    echo "Model '$MODEL' not found in 'ollama list'."
    echo "Pull it first (q4 default, ~4.7 GB):   ollama pull $MODEL"
    echo "Available models:"
    ollama list
    exit 1
  fi
  echo "Model OK."
  echo "NOTE: on a 4 GB VRAM GPU, $MODEL runs with CPU offloading;"
  echo "      expect several minutes per generation (full grid: hours)."
elif [[ "$PROVIDER" == "gemini" ]]; then
  echo "== Preflight: Gemini (hosted reference, REST; no extra deps) =="
  if [[ -z "${GOOGLE_API_KEY:-}" ]]; then
    echo "ERROR: export GOOGLE_API_KEY=<your AI Studio key>" >&2
    exit 1
  fi
  python3 -c "import requests" 2>/dev/null || {
    echo "ERROR: 'requests' is not installed in this venv" >&2
    exit 1
  }
else
  echo "ERROR: unknown SCALE_PROVIDER='$PROVIDER' (ollama|gemini)" >&2
  exit 1
fi

echo
echo "== Running scale-reference grid =="
python3 run_scale_reference.py

echo
echo "== Consolidating =="
python3 run_scale_reference.py --consolidate