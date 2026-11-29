#!/usr/bin/env python3
# ================================================================
# run_deterministic_baseline.py
"""Baseline determinista PUML -> SQL (sin LLM).

Para cada schema x motor:
  1. Genera DDL canonico con ai.services.puml2sql.
  2. Lo parsea con el parser SQL del pipeline.
  3. Valida contra el SchemaModel esperado y calcula metricas
     estructurales con las mismas funciones del pipeline.

Ademas ejecuta una suite de falsos positivos: variantes sintacticas
equivalentes del DDL canonico que el validador DEBE aceptar
(alias de tipos, PK inline vs. a nivel tabla, reorden de columnas
y reorden de tablas). Una variante rechazada es un falso positivo.

Uso:
  python3 run_deterministic_baseline.py

Salida:
  reports/deterministic_baseline.json
  reports/deterministic_baseline.md
  reports/deterministic_baseline.tex
  reports/deterministic_migrations/migration_{schema}_{db}.sql
"""
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai.services.puml_parser import parse_puml_schema
from ai.services.puml2sql import generate_ddl, generate_migration
from ai.services.sql_parser import parse_sql_schema
from ai.services.structural_validator import validate_schema
from ai.services.evaluation import compute_structural_metrics

SCHEMAS = ["basico", "biblio", "northwind", "innova", "postulaciones"]
DBS = ["mysql", "postgres", "sqlite"]
OUT_DIR = os.path.join("reports")
MIG_DIR = os.path.join(OUT_DIR, "deterministic_migrations")

BLOCK_RE = re.compile(r'(CREATE TABLE \w+ \(\n)(.*?)(\n\);)', re.S)


# ----------------------------------------------------------------
# Suite de falsos positivos: variantes sintacticas equivalentes
# ----------------------------------------------------------------

def _variant_alias_types(ddl: str, db: str) -> str:
  """Alias de tipos que canonizan a la misma etiqueta interna."""
  out = ddl.replace('VARCHAR(255)', 'TEXT')
  out = out.replace('DECIMAL(10,2)', 'NUMERIC(10,2)')
  out = out.replace('TIMESTAMP', 'DATETIME')
  out = re.sub(r'\bBOOLEAN\b', 'BOOL', out)
  if db == 'mysql':
    out = re.sub(r'\bINT\b', 'BIGINT', out)
  else:
    out = re.sub(r'\bINTEGER\b', 'INT', out)
  return out


def _variant_inline_pk(ddl: str) -> str:
  """PRIMARY KEY de una columna: de constraint a nivel tabla a inline."""
  def fix_block(m):
    lines = m.group(2).split(',\n')
    pk_idx = [i for i, l in enumerate(lines)
              if l.strip().startswith('PRIMARY KEY (')]
    if len(pk_idx) != 1:
      return m.group(0)
    pk_match = re.fullmatch(r'\s*PRIMARY KEY \((\w+)\)', lines[pk_idx[0]])
    if not pk_match:  # PK compuesta: se deja a nivel tabla
      return m.group(0)
    col = pk_match.group(1)
    lines.pop(pk_idx[0])
    for i, line in enumerate(lines):
      if re.match(rf'\s*{re.escape(col)}\s', line):
        lines[i] = line + ' PRIMARY KEY'
        break
    return m.group(1) + ',\n'.join(lines) + m.group(3)
  return BLOCK_RE.sub(fix_block, ddl)


def _variant_reorder_columns(ddl: str, seed: int = 7) -> str:
  """Reordena las columnas dentro de cada CREATE TABLE."""
  rnd = random.Random(seed)

  def fix_block(m):
    lines = m.group(2).split(',\n')
    cols = [l for l in lines
            if not l.strip().startswith(('PRIMARY KEY', 'FOREIGN KEY'))]
    cons = [l for l in lines
            if l.strip().startswith(('PRIMARY KEY', 'FOREIGN KEY'))]
    rnd.shuffle(cols)
    return m.group(1) + ',\n'.join(cols + cons) + m.group(3)
  return BLOCK_RE.sub(fix_block, ddl)


def _variant_reorder_tables(ddl: str, seed: int = 13) -> str:
  """Reordena los CREATE TABLE (la validacion es por conjuntos)."""
  rnd = random.Random(seed)
  stmts = [s.strip() for s in ddl.split('\n\n') if s.strip()]
  rnd.shuffle(stmts)
  return '\n\n'.join(stmts) + '\n'


VARIANTS = [
  ('alias_types', _variant_alias_types),
  ('inline_pk', lambda ddl, db: _variant_inline_pk(ddl)),
  ('reorder_columns', lambda ddl, db: _variant_reorder_columns(ddl)),
  ('reorder_tables', lambda ddl, db: _variant_reorder_tables(ddl)),
]


# ----------------------------------------------------------------
# Nucleo
# ----------------------------------------------------------------

def _composite(metrics: dict) -> float:
  axes = [
    metrics['table_accuracy'],
    metrics['column_accuracy'],
    metrics['data_type_accuracy'],
    metrics['primary_key_accuracy'],
    metrics['foreign_key_accuracy'],
  ]
  vals = [a for a in axes if a is not None]
  return round(sum(vals) / len(vals), 4) if vals else 0.0


def _check(ddl: str, expected, db: str) -> tuple[bool, dict]:
  generated = parse_sql_schema(ddl, db)
  report = validate_schema(expected, generated)
  metrics = compute_structural_metrics(report)
  ok = report.is_valid and metrics['full_schema_accuracy'] == 1.0
  return ok, metrics


def main() -> None:
  os.makedirs(OUT_DIR, exist_ok=True)
  os.makedirs(MIG_DIR, exist_ok=True)

  baseline_rows = []
  fp_rows = []
  type_usage = {}

  for schema_name in SCHEMAS:
    puml = os.path.join("schemas", f"{schema_name}.puml")
    if not os.path.exists(puml):
      print(f"[skip] no existe {puml}")
      continue
    expected = parse_puml_schema(puml)
    types_used = sorted({c.type for t in expected.tables.values()
                         for c in t.columns.values()})
    type_usage[schema_name] = types_used

    for db in DBS:
      ddl = generate_ddl(expected, db)

      # 1) Baseline determinista
      ok, metrics = _check(ddl, expected, db)
      baseline_rows.append({
        'schema': schema_name,
        'db': db,
        'tables': len(expected.tables),
        'is_valid': ok,
        'composite_ta': _composite(metrics),
        'full_schema': metrics['full_schema_accuracy'],
        'axes': {
          'table': metrics['table_accuracy'],
          'column': metrics['column_accuracy'],
          'type': metrics['data_type_accuracy'],
          'pk': metrics['primary_key_accuracy'],
          'fk': metrics['foreign_key_accuracy'],
        },
      })
      print(f"[baseline] {schema_name:15s} {db:9s} "
            f"valid={ok} TA={_composite(metrics):.4f}")

      # 2) Suite de falsos positivos
      for vname, vfunc in VARIANTS:
        vddl = vfunc(ddl, db)
        vok, _ = _check(vddl, expected, db)
        fp_rows.append({
          'schema': schema_name, 'db': db,
          'variant': vname, 'accepted': vok,
        })
        if not vok:
          print(f"[FP] {schema_name} {db} {vname}: RECHAZADA (falso positivo)")

      # 3) Migracion DBMate para ejecucion manual opcional
      block, _ = generate_migration(puml, db)
      out_sql = os.path.join(MIG_DIR, f"migration_{schema_name}_{db}.sql")
      with open(out_sql, 'w', encoding='utf-8') as fh:
        fh.write(block)

  # ------------------------------------------------------------
  # Resumen y archivos de salida
  # ------------------------------------------------------------
  n_base = len(baseline_rows)
  n_base_ok = sum(1 for r in baseline_rows if r['is_valid'])
  n_fp = len(fp_rows)
  n_fp_bad = sum(1 for r in fp_rows if not r['accepted'])

  print("\n================ RESUMEN ================")
  print(f"Baseline: {n_base_ok}/{n_base} configuraciones validas (TA=1.0)")
  print(f"FP suite: {n_fp - n_fp_bad}/{n_fp} variantes aceptadas, "
        f"{n_fp_bad} falsos positivos")
  print("\nTipos internos por schema (pre-flight uuid/blob):")
  for s, ts in type_usage.items():
    print(f"  {s:15s} -> {', '.join(ts)}")

  summary = {
    'baseline_ok': n_base_ok, 'baseline_total': n_base,
    'fp_rejected': n_fp_bad, 'fp_total': n_fp,
    'type_usage': type_usage,
    'baseline': baseline_rows, 'fp_suite': fp_rows,
  }
  with open(os.path.join(OUT_DIR, 'deterministic_baseline.json'), 'w',
            encoding='utf-8') as fh:
    json.dump(summary, fh, indent=2, ensure_ascii=False)

  # Markdown
  lines = ["# Deterministic PUML-to-SQL baseline", "",
           f"Baseline valid: {n_base_ok}/{n_base}; "
           f"FP suite rejected: {n_fp_bad}/{n_fp}", "",
           "| Schema | Engine | Tables | Valid | Composite TA | Full schema |",
           "|---|---|---|---|---|---|"]
  for r in baseline_rows:
    lines.append(
      f"| {r['schema']} | {r['db']} | {r['tables']} | "
      f"{'yes' if r['is_valid'] else 'NO'} | {r['composite_ta']:.3f} | "
      f"{r['full_schema']:.3f} |"
    )
  lines += ["", "| Schema | Engine | Variant | Accepted |", "|---|---|---|---|"]
  for r in fp_rows:
    lines.append(f"| {r['schema']} | {r['db']} | {r['variant']} | "
                 f"{'yes' if r['accepted'] else 'NO'} |")
  with open(os.path.join(OUT_DIR, 'deterministic_baseline.md'), 'w',
            encoding='utf-8') as fh:
    fh.write('\n'.join(lines) + '\n')

  # LaTeX (misma envoltura que consistency-matrix.tex)
  tex = ["% deterministic_baseline.tex %", "\\begin{table}",
         "\\begin{adjustwidth}{-\\extralength}{0cm}", "\\centering",
         "\\caption{Deterministic PUML-to-SQL baseline: structural "
         "validation of canonical DDL generated without an LLM.}",
         "\\label{tab:det_baseline}", "", "\\footnotesize",
         "\\setlength{\\tabcolsep}{4pt}", "",
         "\\begin{tabular}{llccccc}", "\\toprule",
         "Schema & Engine & Tables & Valid & Composite TA & Full schema \\\\",
         "\\midrule"]
  for r in baseline_rows:
    tex.append(
      f"\\texttt{{{r['schema']}.puml}} & {r['db']} & {r['tables']} & "
      f"{'yes' if r['is_valid'] else 'NO'} & {r['composite_ta']:.3f} & "
      f"{r['full_schema']:.3f} \\\\"
    )
  tex += ["\\bottomrule", "\\end{tabular}", "\\end{adjustwidth}",
          "\\end{table}", ""]
  with open(os.path.join(OUT_DIR, 'deterministic_baseline.tex'), 'w',
            encoding='utf-8') as fh:
    fh.write('\n'.join(tex))

  print(f"\nArchivos escritos en {OUT_DIR}/")


if __name__ == '__main__':
  main()