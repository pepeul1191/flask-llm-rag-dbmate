#!/usr/bin/env python3
"""
verify_det_baseline.py — Re-verifica el deterministic baseline (TA = 1.000)
tras el parche de puml2sql.py (BYTEA + identificadores entrecomillados en
PostgreSQL). Sin LLM; segundos.

Destino en el repositorio: <repo_root>/verify_det_baseline.py

Para cada una de las 15 configuraciones schema-engine:
  1. generate_migration(puml, db) -> (bloque DBMate, schema esperado)
  2. parse_sql_schema(bloque, db) -> schema parseado (round-trip)
  3. validate_schema(esperado, parseado) -> ValidationReport
La configuracion pasa si report.is_valid (las cinco axes + nullability).

Exit codes: 0 todas validas, 1 alguna fallo, 2 PUML no encontrado.
"""
import sys

from ai.services.puml2sql import generate_migration
from ai.services.sql_parser import parse_sql_schema
from ai.services.structural_validator import validate_schema

SCHEMAS = ["basico", "biblio", "innova", "northwind", "postulaciones"]
DBS = ["sqlite", "mysql", "postgres"]

PUML_CANDIDATES = [
    "data/{s}.puml", "data/schemas/{s}.puml", "puml/{s}.puml",
    "schemas/{s}.puml", "benchmarks/{s}.puml", "{s}.puml",
]

import os


def find_puml(schema):
    for pat in PUML_CANDIDATES:
        p = pat.format(s=schema)
        if os.path.isfile(p):
            return p
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in
                   ("venv", ".venv", "node_modules", ".git", "tmp",
                    "exec_runs", "runs", "runs2", "runs3")]
        if f"{schema}.puml" in files:
            return os.path.join(root, f"{schema}.puml")
    return None


def main():
    fails = 0
    print(f"{'Schema':<14}{'DB':<10}{'Valid':<7}Detalle")
    for s in SCHEMAS:
        puml = find_puml(s)
        if not puml:
            print(f"{s:<14}{'-':<10}PUML no encontrado")
            sys.exit(2)
        for db in DBS:
            block, expected = generate_migration(puml, db)
            parsed = parse_sql_schema(block, db)
            rep = validate_schema(expected, parsed)
            ok = rep.is_valid
            if not ok:
                fails += 1
            detail = "OK" if ok else rep.summary().replace("\n", " | ")
            print(f"{s:<14}{db:<10}{str(ok):<7}{detail}")
    print("=" * 50)
    print(f"{15 - fails}/15 configuraciones validas (esperado: 15/15)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()