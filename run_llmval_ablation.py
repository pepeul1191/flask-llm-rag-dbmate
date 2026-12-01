#!/usr/bin/env python3
# ================================================================
# run_llmval_ablation.py — cuarto modo de ablacion: llm_validation
"""Ablacion llm+validacion SIN retrieval (Reviewer 3, roja #1).

Completa el diseño 2x2 (retrieval x validacion) del paper:

                  sin validacion      con validacion
  sin retrieval   llm_only            llm_validation  <- ESTE SCRIPT
  con retrieval   rag                 rag_validation

Por cada celda (llm, schema, db) del modo llm_only de docs/summary.csv
(60 celdas: 4 LLM x 5 schemas x 3 DB), EN LA MISMA SESION:

  1. Cadena directa SIN retriever (_build_chain("llm_only", ...)).
     No se usa Chroma ni embeddings: es el mismo prompt de llm_only.
  2. Bucle de correccion identico al de rag_validation (mismo score
     compuesto, mismo max_iter, misma retencion de la MEJOR iteracion),
     pero la regeneracion con feedback usa generate_sql_migrations_direct
     en lugar de generate_sql_migrations_with_rag.
  3. Se registran TA/FK/Full de la mejor iteracion y la traza por
     iteracion, junto con los valores historicos de llm_only de
     docs/summary.csv para la comparacion pareada.

Requisito: ai/services/migration_generator.py debe aceptar
extra_instructions en generate_sql_migrations_direct (parche incluido
en la entrega; el script lo verifica al arrancar).

Uso:
  OLLAMA_MODEL=llama3.2 python3 run_llmval_ablation.py --schema basico --db sqlite
      Procesa una sola celda e imprime la fila CSV con prefijo ROW|.
      Si la celda ya tiene JSON, solo reimprime su fila (idempotente).
  OLLAMA_MODEL=llama3.2 python3 run_llmval_ablation.py
      Procesa todas las celdas llm_only del modelo activo.
  python3 run_llmval_ablation.py --consolidate
      Escribe reports/llm_validation.csv con todas las celdas.

Codigos de salida: 0 = ok, 3 = celda fuera de la rejilla llm_only o
sin puml (skip), 1 = error, 2 = migration_generator.py sin parche.

Salidas:
  reports/llm_validation/<llm>_<schema>_<db>.json  (detalle por celda)
  reports/llm_validation.csv                       (consolidado)
El CSV operativo lo gestiona run_llmval_ablation.sh en docs/summary3.csv.
"""
import csv
import inspect
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Las funciones del pipeline viven en ai/main.py (el runner hace
# 'from ai.main import execute'). NO usar 'import main' a secas:
# existe otro main.py en la raiz (Flask) que no tiene estas funciones.
from ai.main import (
  MAX_CORRECTION_ITERATIONS,
  _build_chain,
  _validate_structure,
)
from ai.services.migration_generator import generate_sql_migrations_direct
from ai.services.retrieval import MODEL_NAME

# El bucle con feedback exige el parche de extra_instructions en la
# generacion directa. Sin el, llm_validation degradaria a una pasada.
if "extra_instructions" not in inspect.signature(
    generate_sql_migrations_direct).parameters:
  print("ERROR: generate_sql_migrations_direct no acepta "
        "'extra_instructions'. Reemplaza ai/services/migration_generator.py "
        "por la version parcheada antes de ejecutar.", file=sys.stderr)
  sys.exit(2)

SUMMARY_CSV = os.path.join("docs", "summary.csv")
if not os.path.exists(SUMMARY_CSV):
  SUMMARY_CSV = os.path.join("summary.csv")
OUT_DIR = os.path.join("reports", "llm_validation")
CSV_COLS = ['llm', 'schema', 'db', 'iters_lv',
            'ta_llm', 'ta_lv', 'fk_llm', 'fk_lv',
            'full_llm', 'full_lv', 'iters_ta']


def _score(metrics: dict) -> float:
  """Mismo score compuesto del bucle de correccion (ai/main.py)."""
  if not metrics:
    return -1.0
  return (
    metrics.get("table_accuracy", 0) * 2.0
    + (metrics.get("foreign_key_accuracy") or 0) * 3.0
    + metrics.get("f1", 0)
    + metrics.get("full_schema_accuracy", 0) * 5.0
  )


def _composite(metrics: dict) -> float | None:
  """TA compuesto = media de los 5 ejes (fk None se excluye), como en
  la columna table_acc de summary.csv."""
  if not metrics:
    return None
  axes = [
    metrics.get('table_accuracy'),
    metrics.get('column_accuracy'),
    metrics.get('data_type_accuracy'),
    metrics.get('primary_key_accuracy'),
    metrics.get('foreign_key_accuracy'),
  ]
  vals = [a for a in axes if a is not None]
  return round(sum(vals) / len(vals), 4) if vals else None


def _generate_with_correction_direct(chain, db_type: str, puml_file: str,
                                     max_iter: int = MAX_CORRECTION_ITERATIONS):
  """Espejo de ai.main._generate_with_correction pero SIN retrieval:
  la primera pasada y las regeneraciones con feedback usan la cadena
  directa de llm_only. Devuelve (best_sql, best_iter, best_report,
  best_metrics, trace)."""
  trace = []

  # Primera pasada (identica a 'llm_only')
  sql = generate_sql_migrations_direct(chain, db_type, puml_file)
  if not sql or sql.startswith("Error:"):
    return sql, 0, None, None, trace

  best = {"sql": sql, "score": -1.0, "iter": 0,
          "report": None, "metrics": None}

  for i in range(max_iter):
    try:
      report, metrics = _validate_structure(
        puml_file, sql, db_type, verbose=False
      )
    except Exception as e:
      print(f"[llm_validation] error validando iteracion {i}: {e}",
            file=sys.stderr)
      break

    trace.append(_composite(metrics))
    score = _score(metrics)
    print(f"[llm_validation iter {i}] score={score:.2f} "
          f"TA={_composite(metrics)}", file=sys.stderr, flush=True)

    if score > best["score"]:
      best = {"sql": sql, "score": score, "iter": i,
              "report": report, "metrics": metrics}

    # Exito: no hay nada que corregir
    if report is None or report.is_valid:
      if i > 0:
        print(f"[llm_validation] validacion OK tras {i} iteracion(es)",
              file=sys.stderr)
      return sql, i, report, metrics, trace

    # Regenerar con feedback (mismo summary que rag_validation)
    print(f"[llm_validation] correccion {i+1}/{max_iter}",
          file=sys.stderr, flush=True)
    sql = generate_sql_migrations_direct(
      chain, db_type, puml_file,
      extra_instructions=report.summary(),
    )
    if not sql or sql.startswith("Error:"):
      break

  # Devolver la MEJOR iteracion encontrada (misma regla que ai/main.py)
  if best["iter"] != max_iter - 1:
    print(f"[llm_validation] revertido a iteracion {best['iter']} "
          f"(score={best['score']:.2f})", file=sys.stderr)
  return (best["sql"], best["iter"], best["report"], best["metrics"],
          trace)


def _load_llm_only_cells() -> dict:
  """Celdas (llm, schema, db) del modo llm_only en summary.csv, con sus
  metricas historicas para la comparacion pareada."""
  cells = {}
  with open(SUMMARY_CSV, newline='', encoding='utf-8') as fh:
    for row in csv.DictReader(fh):
      if row['mode'] != 'llm_only':
        continue
      key = (row['llm'], row['schema'], row['db'])
      def _f(col):
        try:
          return float(row[col])
        except (TypeError, ValueError):
          return None
      cells[key] = {
        'ta_llm': _f('table_acc'),
        'fk_llm': _f('fk_acc'),
        'full_llm': _f('full_schema'),
        'status_llm': row['status'],
      }
  return cells


def _cell_file(llm: str, schema: str, db: str) -> str:
  tag = re.sub(r'[^A-Za-z0-9._-]', '_', llm)
  return os.path.join(OUT_DIR, f"{tag}_{schema}_{db}.json")


def _row_of(rec: dict) -> str:
  trace = ';'.join('' if v is None else str(v) for v in rec['iters_ta'])
  vals = [rec.get(c) for c in CSV_COLS if c != 'iters_ta'] + [trace]
  return 'ROW|' + ','.join('' if v is None else str(v) for v in vals)


def run_cell(llm: str, schema: str, db: str, hist: dict) -> dict:
  """Ejecuta (o recupera) una celda y devuelve su registro."""
  os.makedirs(OUT_DIR, exist_ok=True)
  path = _cell_file(llm, schema, db)
  if os.path.exists(path):
    with open(path, encoding='utf-8') as fh:
      return json.load(fh)

  puml_file = os.path.join("schemas", f"{schema}.puml")
  # Cadena directa: sin vector DB, sin Chroma, mismo prompt de llm_only.
  chain = _build_chain("llm_only", None, puml_file)

  print(f"[{schema}/{db}] llm_validation ...", file=sys.stderr, flush=True)
  sql_lv, iters_lv, _, metrics_lv, trace = _generate_with_correction_direct(
    chain, db, puml_file
  )
  ta_lv = _composite(metrics_lv)
  fk_lv = (metrics_lv.get('foreign_key_accuracy') if metrics_lv else None)
  full_lv = (metrics_lv.get('full_schema_accuracy') if metrics_lv else None)

  rec = {
    'v': 1, 'llm': llm, 'schema': schema, 'db': db,
    'iters_lv': int(iters_lv or 0),
    'ta_lv': ta_lv, 'fk_lv': fk_lv, 'full_lv': full_lv,
    'iters_ta': trace,
    'ta_llm': hist.get('ta_llm'), 'fk_llm': hist.get('fk_llm'),
    'full_llm': hist.get('full_llm'), 'status_llm': hist.get('status_llm'),
  }
  with open(path, 'w', encoding='utf-8') as fh:
    json.dump(rec, fh, indent=2, ensure_ascii=False)
  return rec


def consolidate() -> None:
  rows = []
  if os.path.isdir(OUT_DIR):
    for fname in sorted(os.listdir(OUT_DIR)):
      if fname.endswith('.json'):
        with open(os.path.join(OUT_DIR, fname), encoding='utf-8') as fh:
          rec = json.load(fh)
          if rec.get('v') == 1:
            rows.append(rec)
  out = os.path.join('reports', 'llm_validation.csv')
  with open(out, 'w', newline='', encoding='utf-8') as fh:
    writer = csv.DictWriter(fh, fieldnames=CSV_COLS)
    writer.writeheader()
    for r in sorted(rows, key=lambda x: (x['llm'], x['schema'], x['db'])):
      row = dict(r)
      row['iters_ta'] = ';'.join(
        '' if v is None else str(v) for v in r['iters_ta'])
      writer.writerow({c: row.get(c) for c in CSV_COLS})
  print(f"Consolidado: {len(rows)} celdas -> {out}")


def main_run() -> int:
  args = sys.argv[1:]
  if '--consolidate' in args:
    consolidate()
    return 0

  schema = db = None
  if '--schema' in args:
    schema = args[args.index('--schema') + 1]
  if '--db' in args:
    db = args[args.index('--db') + 1]

  cells = _load_llm_only_cells()
  targets = [(MODEL_NAME, schema, db)] if (schema and db) else [
    key for key in sorted(cells) if key[0] == MODEL_NAME
  ]

  rc = 0
  for key in targets:
    if key not in cells:
      print(f"[skip] celda fuera de la rejilla llm_only: {key}",
            file=sys.stderr)
      rc = 3
      continue
    puml = os.path.join("schemas", f"{key[1]}.puml")
    if not os.path.exists(puml):
      print(f"[skip] no existe {puml}", file=sys.stderr)
      rc = 3
      continue
    rec = run_cell(key[0], key[1], key[2], cells[key])
    print(_row_of(rec), flush=True)
  return rc


if __name__ == '__main__':
  sys.exit(main_run())