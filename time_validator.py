#!/usr/bin/env python3
"""Cronometra el validador estructural sobre los 5 schemas (sin LLM)."""
import glob
import os
import sys
import time

sys.path.insert(0, ".")
from ai.main import _validate_structure  # noqa: E402

SCHEMAS = ["basico", "biblio", "northwind", "innova", "postulaciones"]
REP = 50

for schema in SCHEMAS:
    puml = f"schemas/{schema}.puml"
    if not os.path.isfile(puml):
        print(f"{schema:15s} no existe {puml}")
        continue
    sqls = sorted(glob.glob(f"./tmp/archive/complete_migrations_*_{schema}_*.sql"))
    if not sqls:
        print(f"{schema:15s} sin SQL en tmp/archive")
        continue
    sql_file = sqls[-1]
    db = sql_file.rsplit("_", 1)[-1].replace(".sql", "")  # sqlite|mysql|postgres
    sql = open(sql_file, encoding="utf-8").read()
    times = []
    for _ in range(REP):
        t0 = time.perf_counter()
        _validate_structure(puml, sql, db, verbose=False)
        times.append((time.perf_counter() - t0) * 1000)
    times.sort()
    mean = sum(times) / len(times)
    print(f"{schema:15s} mean={mean:6.1f} ms  median={times[len(times)//2]:6.1f} ms  "
          f"max={times[-1]:6.1f} ms   ({os.path.basename(sql_file)})")