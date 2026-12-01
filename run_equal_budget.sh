#!/usr/bin/env bash
# run_equal_budget.sh — v2: 4 brazos en la MISMA sesion (52 celdas pareadas)
#
# Uso:
#   ./run_equal_budget.sh              # corre todas las combinaciones (52 pareadas, 8 se saltan)
#   ./run_equal_budget.sh --dry-run    # solo lista las combinaciones
#   ./run_equal_budget.sh --resume     # salta celdas ya hechas (marcador done_*.ok)
#   ./run_equal_budget.sh --clean      # borra marcadores, JSONs de celda y reinicia CSV
#
# Filtros opcionales por env var (ejecución puntual):
#   FILTER_LLM="qwen2.5:3b"   ./run_equal_budget.sh
#   FILTER_SCHEMA="basico"    ./run_equal_budget.sh
#   FILTER_DB="sqlite"        ./run_equal_budget.sh
#
# Salidas:
#   docs/summary2.csv                  — una fila por celda (llm, schema, db)
#   reports/equal_budget/*.json        — detalle por celda (candidatas, índices)
#   runs2/master_<ts>.log
#   runs2/<idx>_<llm>_<schema>_<db>.log
#   runs2/done_<llm>_<schema>_<db>.ok

set -u

# ============================================================
# Detectar intérprete de Python (venv > python3 > python)
# ============================================================
if [ -x "./venv/bin/python" ]; then
    PYTHON="./venv/bin/python"
elif [ -x "./venv/bin/python3" ]; then
    PYTHON="./venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON="python"
else
    echo "✗ No se encontró python ni python3 en PATH ni en ./venv"
    exit 1
fi
echo "Python: $PYTHON ($($PYTHON --version 2>&1))"

# ============================================================
# Configuración
# ============================================================
SCHEMAS=(
    "basico"
    "biblio"
    "innova"
    "northwind"
    "postulaciones"
)
LLMS=(
    "llama3.2"
    "qwen2.5:3b"
    "gemma2:2b"
    "deepseek-r1:1.5b-qwen-distill-q8_0"
)
DB_TYPES=("sqlite" "mysql" "postgres")
SUMMARY_IN="docs/summary.csv"

[[ -n "${FILTER_LLM:-}"    ]] && LLMS=( "${FILTER_LLM}" )
[[ -n "${FILTER_SCHEMA:-}" ]] && SCHEMAS=( "${FILTER_SCHEMA}" )
[[ -n "${FILTER_DB:-}"     ]] && DB_TYPES=( "${FILTER_DB}" )

# ============================================================
# Flags
# ============================================================
DRY_RUN=0; RESUME=0; CLEAN=0
for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY_RUN=1 ;;
        --resume)  RESUME=1 ;;
        --clean)   CLEAN=1 ;;
        -h|--help)
            sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'
            exit 0 ;;
        *) echo "Arg desconocido: $arg"; exit 1 ;;
    esac
done

# ============================================================
# Pre-flight
# ============================================================
if [ ! -f "$SUMMARY_IN" ]; then
    echo "✗ No existe $SUMMARY_IN (se necesita para las 52 celdas pareadas)"
    exit 1
fi
if [ ! -f "run_equal_budget.py" ]; then
    echo "✗ No existe run_equal_budget.py en el directorio actual"
    exit 1
fi

# ============================================================
# Directorios y archivos de salida
# ============================================================
RUNS_DIR="runs2"
mkdir -p "$RUNS_DIR" reports/equal_budget docs

if [ $CLEAN -eq 1 ]; then
    rm -f "$RUNS_DIR"/done_*.ok
    rm -f reports/equal_budget/*.json
fi

MASTER_LOG="${RUNS_DIR}/master_$(date +%Y%m%d_%H%M%S).log"
CSV="docs/summary2.csv"

if [ ! -f "$CSV" ] || [ $CLEAN -eq 1 ]; then
    echo "llm,schema,db,n,iters_rv,ta_rag,ta_rv,ta_random,ta_bestof,full_rag,full_rv,full_random,full_bestof,candidates_ta" > "$CSV"
fi

TOTAL=$(( ${#LLMS[@]} * ${#SCHEMAS[@]} * ${#DB_TYPES[@]} ))
RUN_IDX=0; FAILED=0; SKIPPED=0; NOTPAIRED=0

trap 'echo ""; echo "Interrumpido. CSV parcial: $CSV"; echo "Master log: $MASTER_LOG"; exit 130' INT

# ============================================================
# Cabecera
# ============================================================
{
    echo "============================================================"
    echo "RUN EQUAL BUDGET v2 — $(date)"
    echo "============================================================"
    echo "Python    : $PYTHON ($($PYTHON --version 2>&1))"
    echo "LLMs      : ${#LLMS[@]}  ->  ${LLMS[*]}"
    echo "Schemas   : ${#SCHEMAS[@]}  ->  ${SCHEMAS[*]}"
    echo "DB types  : ${#DB_TYPES[@]}  ->  ${DB_TYPES[*]}"
    echo "Total runs: $TOTAL  (celdas no pareadas se saltan; esperadas: 52)"
    echo "Modo      : dry=$DRY_RUN resume=$RESUME clean=$CLEAN"
    echo "Master log: $MASTER_LOG"
    echo "CSV       : $CSV"
    echo "============================================================"
    echo ""
} | tee "$MASTER_LOG"

[ $DRY_RUN -eq 1 ] && echo "(modo dry-run: no se ejecutará nada)"

# ============================================================
# Bucle principal
# ============================================================
for LLM in "${LLMS[@]}"; do
    LLM_TAG=$(printf '%s' "$LLM" | tr -c 'A-Za-z0-9._-' '_')

    for SCHEMA in "${SCHEMAS[@]}"; do

        for DB_TYPE in "${DB_TYPES[@]}"; do
            RUN_IDX=$((RUN_IDX + 1))
            MARKER="${RUNS_DIR}/done_${LLM_TAG}_${SCHEMA}_${DB_TYPE}.ok"

            if [ $RESUME -eq 1 ] && [ -f "$MARKER" ]; then
                echo "[$RUN_IDX/$TOTAL] SKIP $LLM / $SCHEMA / $DB_TYPE (ya hecho)" \
                    | tee -a "$MASTER_LOG"
                SKIPPED=$((SKIPPED + 1))
                continue
            fi

            RUN_LOG="${RUNS_DIR}/$(printf '%03d' "$RUN_IDX")_${LLM_TAG}_${SCHEMA}_${DB_TYPE}.log"

            {
                echo ""
                echo "############################################################"
                echo "[$RUN_IDX/$TOTAL] $(date)"
                echo "  LLM     : $LLM"
                echo "  Schema  : $SCHEMA"
                echo "  DB      : $DB_TYPE"
                echo "  Log     : $RUN_LOG"
                echo "############################################################"
            } | tee -a "$MASTER_LOG"

            if [ $DRY_RUN -eq 1 ]; then
                echo "  (dry-run)" | tee -a "$MASTER_LOG"
                continue
            fi

            # --- Ejecutar celda ---
            export OLLAMA_MODEL="$LLM"
            T0=$(date +%s)
            "$PYTHON" run_equal_budget.py --schema "$SCHEMA" --db "$DB_TYPE" \
                > "$RUN_LOG" 2>&1
            RC=$?
            T1=$(date +%s)
            DUR=$((T1 - T0))

            if [ $RC -eq 3 ]; then
                echo "  – NO PAREADA (${DUR}s), se omite" | tee -a "$MASTER_LOG"
                NOTPAIRED=$((NOTPAIRED + 1))
                continue
            fi

            if [ $RC -ne 0 ]; then
                echo "  ✗ FALLÓ (rc=$RC, ${DUR}s) — ver $RUN_LOG" | tee -a "$MASTER_LOG"
                FAILED=$((FAILED + 1))
                continue
            fi

            ROW=$(grep '^ROW|' "$RUN_LOG" | tail -1 | sed 's/^ROW|//')
            if [ -z "$ROW" ]; then
                echo "  ⚠️  Sin fila ROW (${DUR}s) — ver $RUN_LOG" | tee -a "$MASTER_LOG"
                FAILED=$((FAILED + 1))
                continue
            fi

            echo "$ROW" >> "$CSV"
            touch "$MARKER"

            {
                echo "  ✓ OK (${DUR}s)"
                echo "$ROW" | "$PYTHON" -c '
import sys
hdr = ["LLM","Schema","DB","N","It","TA_rag","TA_rv","TA_rnd","TA_best","Full_rv","Full_best","Cands"]
print("  " + " ".join(f"{h:<9}" for h in hdr))
for line in sys.stdin:
    parts = line.strip().split(",")
    print("  " + " ".join(f"{(v if v else chr(45))[:9]:<9}" for v in parts))
'
            } | tee -a "$MASTER_LOG"

        done
    done
done

# ============================================================
# Resumen final
# ============================================================
{
    echo ""
    echo "============================================================"
    echo "FIN $(date)"
    echo "============================================================"
    echo "Total runs  : $TOTAL"
    echo "Ejecutados  : $((TOTAL - SKIPPED - FAILED - NOTPAIRED))"
    echo "Fallidos    : $FAILED"
    echo "Saltados    : $SKIPPED"
    echo "No pareadas : $NOTPAIRED"
    echo "Filas CSV   : $(($(wc -l < "$CSV") - 1))  (esperadas: 52 al completar)"
    echo "CSV         : $CSV"
    echo "Master log  : $MASTER_LOG"
    echo "============================================================"
} | tee -a "$MASTER_LOG"