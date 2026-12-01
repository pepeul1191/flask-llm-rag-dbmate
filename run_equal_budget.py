#!/usr/bin/env python3
# ================================================================
# run_equal_budget.py  (v2 — cuatro brazos en la MISMA sesion)
"""Experimento de presupuestos de regeneracion igualados (Reviewer 3).

Por cada una de las 52 celdas pareadas (llm, schema, db) del analisis
de Wilcoxon, y EN LA MISMA SESION de generacion:

  1. rag_validation fresco: bucle de correccion con feedback
     (_generate_with_correction). Se registran TA e iteraciones.
  2. N = 1 + iteraciones frescas (presupuesto igualado por celda,
     misma convencion que la columna iters de summary.csv).
  3. N candidatas independientes SIN feedback (mismo prompt RAG):
       - candidata 0  -> brazo "rag" fresco (1 sola generacion)
       - brazo A      -> seleccion aleatoria (loteria pura)
       - brazo B      -> mejor por score del validador, sin feedback

Uso:
  OLLAMA_MODEL=llama3.2 python3 run_equal_budget.py --schema basico --db sqlite
      Procesa una sola celda y imprime la fila CSV con prefijo ROW|.
      Si la celda ya tiene JSON, solo reimprime su fila (idempotente).
  OLLAMA_MODEL=llama3.2 python3 run_equal_budget.py
      Procesa todas las celdas pareadas del modelo activo.
  python3 run_equal_budget.py --consolidate
      Escribe reports/equal_budget.csv con todas las celdas.

Codigos de salida: 0 = ok, 3 = celda no pareada o sin puml (skip),
1 = error.

Salidas:
  reports/equal_budget/<llm>_<schema>_<db>.json  (detalle por celda)
  reports/equal_budget.csv                       (consolidado)
El CSV operativo lo gestiona run_equal_budget.sh en docs/summary2.csv.
"""
import csv
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Las funciones del pipeline viven en ai/main.py (el runner hace
# 'from ai.main import execute'). NO usar 'import main' a secas:
# existe otro main.py en la raiz (Flask) que no tiene estas funciones.
from ai.main import (
  _build_chain,
  _generate_migrations,
  _generate_with_correction,
  _load_vector_db,
)
from ai.services.evaluation import compute_structural_metrics
from ai.services.puml_parser import parse_puml_schema
from ai.services.retrieval import MODEL_NAME

SUMMARY_CSV = os.path.join("docs", "summary.csv")
if not os.path.exists(SUMMARY_CSV):
  SUMMARY_CSV = os.path.join("summary.csv")
OUT_DIR = os.path.join("reports", "equal_budget")
CSV_COLS = ['llm', 'schema', 'db', 'n', 'iters_rv',
            'ta_rag', 'ta_rv', 'ta_random', 'ta_bestof',
            'full_rag', 'full_rv', 'full_random', 'full_bestof',
            'candidates_ta']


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


def _validate_sql(puml_file: str, sql: str, db: str):
  """Parsea y valida un SQL completo; devuelve metricas o None."""
  from ai.services.sql_parser import parse_sql_schema
  from ai.services.structural_validator import validate_schema
  try:
    expected = parse_puml_schema(puml_file)
    generated = parse_sql_schema(sql, db)
  except Exception:
    return None
  report = validate_schema(expected, generated)
  return compute_structural_metrics(report)


def _load_paired_cells() -> set:
  """Celdas (llm, schema, db) con rag y rag_validation OK en summary.csv."""
  rag, rv = set(), set()
  with open(SUMMARY_CSV, newline='', encoding='utf-8') as fh:
    for row in csv.DictReader(fh):
      if row['status'] != 'ok':
        continue
      key = (row['llm'], row['schema'], row['db'])
      if row['mode'] == 'rag':
        rag.add(key)
      elif row['mode'] == 'rag_validation':
        rv.add(key)
  return rag & rv


def _cell_file(llm: str, schema: str, db: str) -> str:
  tag = re.sub(r'[^A-Za-z0-9._-]', '_', llm)
  return os.path.join(OUT_DIR, f"{tag}_{schema}_{db}.json")


def _row_of(rec: dict) -> str:
  cands = ';'.join('' if v is None else str(v) for v in rec['candidates_ta'])
  vals = [rec.get(c) for c in CSV_COLS if c != 'candidates_ta'] + [cands]
  return 'ROW|' + ','.join('' if v is None else str(v) for v in vals)


def run_cell(llm: str, schema: str, db: str) -> dict:
  """Ejecuta (o recupera) una celda y devuelve su registro."""
  os.makedirs(OUT_DIR, exist_ok=True)
  path = _cell_file(llm, schema, db)
  if os.path.exists(path):
    with open(path, encoding='utf-8') as fh:
      return json.load(fh)

  puml_file = os.path.join("schemas", f"{schema}.puml")
  vector_db = _load_vector_db(puml_file)
  chain = _build_chain("rag", vector_db, puml_file)

  # 1) rag_validation fresco (con feedback del validador)
  print(f"[{schema}/{db}] rag_validation fresco ...", file=sys.stderr,
        flush=True)
  sql_rv, iters_rv, _, metrics_rv = _generate_with_correction(
    chain, db, puml_file
  )
  ta_rv = _composite(metrics_rv)
  full_rv = metrics_rv.get('full_schema_accuracy') if metrics_rv else None
  n = 1 + int(iters_rv or 0)

  # 2) N candidatas independientes sin feedback
  cand_ta, cand_full, cand_score = [], [], []
  for i in range(n):
    print(f"[{schema}/{db}] candidata {i+1}/{n} ...", file=sys.stderr,
          flush=True)
    sql = _generate_migrations("rag", chain, db, puml_file)
    if not sql or sql.startswith("Error:"):
      cand_ta.append(None)
      cand_full.append(None)
      cand_score.append(-1.0)
      continue
    metrics = _validate_sql(puml_file, sql, db)
    cand_ta.append(_composite(metrics))
    cand_full.append(
      metrics.get('full_schema_accuracy') if metrics else None
    )
    cand_score.append(_score(metrics))

  # Brazo A: seleccion aleatoria (semilla determinista por celda)
  rng = random.Random(f"{llm}|{schema}|{db}|equal_budget_v2")
  idx_rnd = rng.randrange(n)
  # Brazo B: mejor candidata por score del validador (sin feedback)
  idx_best = max(range(n), key=lambda i: cand_score[i])

  rec = {
    'v': 2, 'llm': llm, 'schema': schema, 'db': db,
    'n': n, 'iters_rv': int(iters_rv or 0),
    'ta_rag': cand_ta[0], 'full_rag': cand_full[0],
    'ta_rv': ta_rv, 'full_rv': full_rv,
    'candidates_ta': cand_ta, 'candidates_full': cand_full,
    'idx_random': idx_rnd, 'idx_best': idx_best,
    'ta_random': cand_ta[idx_rnd], 'ta_bestof': cand_ta[idx_best],
    'full_random': cand_full[idx_rnd], 'full_bestof': cand_full[idx_best],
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
          if rec.get('v') == 2:
            rows.append(rec)
  out = os.path.join('reports', 'equal_budget.csv')
  with open(out, 'w', newline='', encoding='utf-8') as fh:
    writer = csv.DictWriter(fh, fieldnames=CSV_COLS)
    writer.writeheader()
    for r in sorted(rows, key=lambda x: (x['llm'], x['schema'], x['db'])):
      row = dict(r)
      row['candidates_ta'] = ';'.join(
        '' if v is None else str(v) for v in r['candidates_ta'])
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

  cells = _load_paired_cells()
  targets = [(MODEL_NAME, schema, db)] if (schema and db) else [
    key for key in sorted(cells) if key[0] == MODEL_NAME
  ]

  rc = 0
  for key in targets:
    if key not in cells:
      print(f"[skip] celda no pareada o sin datos: {key}",
            file=sys.stderr)
      rc = 3
      continue
    puml = os.path.join("schemas", f"{key[1]}.puml")
    if not os.path.exists(puml):
      print(f"[skip] no existe {puml}", file=sys.stderr)
      rc = 3
      continue
    rec = run_cell(key[0], key[1], key[2])
    print(_row_of(rec), flush=True)
  return rc


if __name__ == '__main__':
  sys.exit(main_run())