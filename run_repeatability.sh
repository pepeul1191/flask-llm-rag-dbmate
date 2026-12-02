#!/usr/bin/env bash
# run_repeatability.sh — wrapper para run_repeatability.py
# (Reviewer 4, C7: varianza de una generacion llm_only; 4 LLM x 3 schemas
# x 1 backend x 5 reps = 60 generaciones, ~30-60 min).
#
# Destino en el repositorio: <repo_root>/run_repeatability.sh
#
# Uso:
#   ./run_repeatability.sh                 # las 4 LLM x 3 schemas x 5 reps
#   FILTER_LLM="llama3.2" ./run_repeatability.sh
#   REPS=3 ./run_repeatability.sh
#   ./run_repeatability.sh --consolidate
set -uo pipefail
cd "$(dirname "$0")"

CONSOL=0
for a in "$@"; do
  case "$a" in
    --consolidate) CONSOL=1 ;;
    -h|--help) sed -n '1,14p' "$0"; exit 0 ;;
    *) echo "flag desconocido: $a"; exit 2 ;;
  esac
done

PY=""
for c in ./venv/bin/python ./.venv/bin/python python3; do
  if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -z "$PY" ] && { echo "no se encontro python"; exit 2; }
echo "Python: $PY ($($PY --version 2>&1))"

if [ $CONSOL -eq 1 ]; then
  $PY run_repeatability.py --consolidate
  exit $?
fi

LLMS="${FILTER_LLM:-llama3.2 qwen2.5:3b gemma2:2b deepseek-r1:1.5b-qwen-distill-q8_0}"
REPS="${REPS:-5}"
DB="${FILTER_DB:-postgres}"

echo "============================================================"
echo "RUN REPEATABILITY — $(date)"
echo "LLMs    : $LLMS"
echo "Reps    : $REPS   Backend: $DB"
echo "============================================================"

for llm in $LLMS; do
  echo "---------------- $llm ----------------"
  OLLAMA_MODEL="$llm" $PY run_repeatability.py --reps "$REPS" --db "$DB"
done

$PY run_repeatability.py --consolidate