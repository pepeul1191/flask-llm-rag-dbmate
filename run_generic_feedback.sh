#!/usr/bin/env bash
# run_generic_feedback.sh — ejecuta el brazo de feedback generico para los
# 4 LLMs del benchmark (52 configuraciones pareadas del equal-budget).
#
# Uso:
#   ./run_generic_feedback.sh [ruta_summary2.csv] [carpeta_schemas]
#   FILTER_LLM="qwen2.5:3b" ./run_generic_feedback.sh   # un solo modelo
set -euo pipefail

CSV="${1:-docs/summary2.csv}"
SCHEMAS_DIR="${2:-schemas}"
# tags tal como los conoce tu Ollama local (verificar con: ollama list)
LLMS=("llama3.2" "qwen2.5:3b" "gemma2:2b" "deepseek-r1:1.5b-qwen-distill-q8_0")

# pre-flight: el modelo debe existir en el servidor Ollama
for LLM in "${LLMS[@]}"; do
  if [ -n "${FILTER_LLM:-}" ] && [ "${LLM%%:*}" != "${FILTER_LLM%%:*}" ]; then
    continue
  fi
  if ! ollama list | awk '{print $1}' | grep -qx "$LLM" \
     && ! ollama list | awk '{print $1}' | grep -qx "$LLM:latest"; then
    echo "!! '$LLM' no aparece en 'ollama list'. Ajusta LLMS en el .sh"
    exit 1
  fi
done

for LLM in "${LLMS[@]}"; do
  # comparacion por nombre canonico: "llama3.2" matchea "llama3.2:3b"
  if [ -n "${FILTER_LLM:-}" ] && [ "${LLM%%:*}" != "${FILTER_LLM%%:*}" ]; then
    continue
  fi
  echo "=============================================="
  echo "  LLM: $LLM"
  echo "=============================================="
  export OLLAMA_MODEL="$LLM"
  python3 run_generic_feedback.py --llm "$LLM" \
    --equal-budget "$CSV" --schemas "$SCHEMAS_DIR"
done

echo "== Consolidando =="
python3 run_generic_feedback.py --consolidate --equal-budget "$CSV"