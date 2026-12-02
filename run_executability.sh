#!/usr/bin/env bash
# run_executability.sh — wrapper para run_executability.py
# (Reviewer 4, Comment 2: ejecutabilidad + rollback de las 15 migraciones
# determinísticas con DBMate; sin LLM; minutos de ejecución).
#
# Destino en el repositorio: <repo_root>/run_executability.sh
#
# Uso:
#   ./run_executability.sh --dry-run          # solo genera y muestra el orden FK
#   ./run_executability.sh                    # las 15 configuraciones
#   FILTER_SCHEMA="basico northwind" ./run_executability.sh
#   FILTER_DB="sqlite" ./run_executability.sh
#   ./run_executability.sh --clean            # limpia reportes/scratch y corre
#   ./run_executability.sh --consolidate      # solo CSV desde reportes/
#
# Conexión (variables de entorno, valores por defecto entre paréntesis):
#   EXEC_MYSQL_URL     (mysql://root:root@127.0.0.1:3306)
#   EXEC_POSTGRES_URL  (postgres://postgres:postgres@127.0.0.1:5432)
#   EXEC_SQLITE_DIR    (exec_runs)
#
# Prerequisitos:
#   - dbmate en PATH (https://github.com/amacneil/dbmate)
#   - drivers python:  pip install pymysql "psycopg[binary]"
#
# export EXEC_MYSQL_URL="mysql://root:123@127.0.0.1:3306"
# export EXEC_POSTGRES_URL="postgres://root:123@127.0.0.1:5432"
set -uo pipefail
cd "$(dirname "$0")"

DRY=0; CLEAN=0; KEEP=0; CONSOL=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --clean) CLEAN=1 ;;
    --keep) KEEP=1 ;;
    --consolidate) CONSOL=1 ;;
    -h|--help) sed -n '1,30p' "$0"; exit 0 ;;
    *) echo "flag desconocido: $a"; exit 2 ;;
  esac
done

# --- venv
PY=""
for c in ./venv/bin/python ./.venv/bin/python python3; do
  if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -z "$PY" ] && { echo "no se encontró python"; exit 2; }
echo "Python: $PY ($($PY --version 2>&1))"

# --- prerequisitos
if ! command -v dbmate >/dev/null 2>&1; then
  echo "ERROR: 'dbmate' no está en PATH."
  echo "  sudo curl -fsSL -o /usr/local/bin/dbmate \\"
  echo "    https://github.com/amacneil/dbmate/releases/latest/download/dbmate-linux-amd64"
  echo "  sudo chmod +x /usr/local/bin/dbmate"
  exit 4
fi

SCHEMAS="${FILTER_SCHEMA:-basico biblio innova northwind postulaciones}"
DBS="${FILTER_DB:-sqlite mysql postgres}"

S_ARG=""; for s in $SCHEMAS; do S_ARG="$S_ARG --schema $s"; done
D_ARG=""; for d in $DBS; do D_ARG="$D_ARG --db $d"; done

EXTRA=""
[ $DRY -eq 1 ] && EXTRA="$EXTRA --dry-run"
[ $CLEAN -eq 1 ] && EXTRA="$EXTRA --clean"
[ $KEEP -eq 1 ] && EXTRA="$EXTRA --keep"

echo "============================================================"
echo "RUN EXECUTABILITY — $(date)"
echo "Schemas : $(echo $SCHEMAS | wc -w) -> $SCHEMAS"
echo "DBs     : $(echo $DBS | wc -w) -> $DBS"
echo "Modo    : dry=$DRY clean=$CLEAN keep=$KEEP"
echo "============================================================"

if [ $CONSOL -eq 1 ]; then
  $PY run_executability.py --consolidate
  exit $?
fi

$PY run_executability.py $S_ARG $D_ARG $EXTRA
RC=$?

if [ $DRY -eq 0 ]; then
  $PY run_executability.py --consolidate
fi
exit $RC