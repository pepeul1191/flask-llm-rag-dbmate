#!/usr/bin/env python3
# ================================================================
# run_repeatability.py — estudio de repetibilidad (Reviewer 4, C7)
"""
Mide la varianza estocastica de UNA generacion llm_only (la primera
pasada de cualquier modo) repitiendo R veces las celdas seleccionadas,
en la misma sesion y sin retrieval ni bucle de correccion.

Diseno por defecto: 4 LLM x 3 schemas (basico, innova, postulaciones)
x 1 backend (postgres) x 5 repeticiones = 60 generaciones (~30-60 min).
Se eligen basico (6 tablas), innova (19) y postulaciones (22) para
cubrir el rango de complejidad; postgres como backend intermedio.

Uso:
  OLLAMA_MODEL=llama3.2 python3 run_repeatability.py
      Todas las celdas del modelo activo (3 schemas x 5 reps).
  OLLAMA_MODEL=llama3.2 python3 run_repeatability.py --schema innova --reps 5
      Una sola celda.
  python3 run_repeatability.py --consolidate
      Escribe reports/repeatability.csv con mean/SD por celda.

Codigos de salida: 0 ok, 1 error, 2 sin OLLAMA_MODEL, 3 sin puml.

Salidas:
  reports/repeatability/<llm>_<schema>_<db>.json
  reports/repeatability.csv (consolidado)
El CSV operativo lo gestiona run_repeatability.sh en docs/summary4.csv.
"""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai.main import _build_chain, _validate_structure
from ai.services.retrieval import MODEL_NAME

SCHEMAS = ["basico", "innova", "postulaciones"]
OUT_DIR = os.path.join("reports", "repeatability")
CSV_COLS = ["llm", "schema", "db", "reps",
            "ta_mean", "ta_sd", "ta_min", "ta_max",
            "fk_mean", "fk_sd", "full_mean", "ta_list"]

PUML_CANDIDATES = [
    "data/{s}.puml", "data/schemas/{s}.puml", "puml/{s}.puml",
    "schemas/{s}.puml", "benchmarks/{s}.puml", "{s}.puml",
]


def _find_puml(schema):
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


def _composite(metrics):
    if not metrics:
        return None
    axes = [metrics.get('table_accuracy'), metrics.get('column_accuracy'),
            metrics.get('data_type_accuracy'),
            metrics.get('primary_key_accuracy'),
            metrics.get('foreign_key_accuracy')]
    vals = [a for a in axes if a is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def run_cell(chain, schema, db, reps):
    puml = _find_puml(schema)
    if not puml:
        print(f"[skip] sin PUML para {schema}", file=sys.stderr)
        sys.exit(3)
    out = {"llm": MODEL_NAME, "schema": schema, "db": db, "reps": []}
    for r in range(reps):
        t0 = time.time()
        from ai.services.migration_generator import (
            generate_sql_migrations_direct)
        sql = generate_sql_migrations_direct(chain, db, puml)
        report, metrics = _validate_structure(puml, sql, db,
                                              verbose=False)
        ta = _composite(metrics)
        fk = (metrics or {}).get("foreign_key_accuracy")
        full = (metrics or {}).get("full_schema_accuracy")
        out["reps"].append({"rep": r + 1, "ta": ta, "fk": fk,
                            "full": full, "secs": round(time.time() - t0, 1)})
        print(f"  rep {r + 1}/{reps}: TA={ta} FK={fk} Full={full} "
              f"({out['reps'][-1]['secs']}s)", flush=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{MODEL_NAME.replace(':', '_')}_"
                                 f"{schema}_{db}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    return out


def _stats(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return ("", "", "", "")
    mean = sum(vals) / len(vals)
    sd = (sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5
    return (round(mean, 4), round(sd, 4), round(min(vals), 4),
            round(max(vals), 4))


def consolidate():
    rows = []
    if os.path.isdir(OUT_DIR):
        for fn in sorted(os.listdir(OUT_DIR)):
            if fn.endswith(".json"):
                with open(os.path.join(OUT_DIR, fn),
                          encoding="utf-8") as f:
                    rows.append(json.load(f))
    if not rows:
        print("[consolidate] no hay JSONs en", OUT_DIR)
        return 1
    csv_path = os.path.join("reports", "repeatability.csv")
    sds = []
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLS)
        for r in rows:
            tas = [x["ta"] for x in r["reps"]]
            fks = [x["fk"] for x in r["reps"]]
            fulls = [x["full"] for x in r["reps"]]
            tm, ts, tmin, tmax = _stats(tas)
            fm, fs, _, _ = _stats(fks)
            um, _, _, _ = _stats(fulls)
            if isinstance(ts, float):
                sds.append(ts)
            w.writerow([r["llm"], r["schema"], r["db"], len(r["reps"]),
                        tm, ts, tmin, tmax, fm, fs, um,
                        ";".join(str(x) for x in tas)])
            print(f"{r['llm']:<38} {r['schema']:<14} {r['db']:<9} "
                  f"TA={tm} +/- {ts}  [{tmin}, {tmax}]")
    if sds:
        print(f"\nceldas={len(sds)}  SD media={sum(sds)/len(sds):.4f}  "
              f"SD max={max(sds):.4f}")
    print("[consolidate] ->", csv_path)
    return 0


def main():
    if "--consolidate" in sys.argv:
        sys.exit(consolidate())
    if not MODEL_NAME:
        print("ERROR: define OLLAMA_MODEL", file=sys.stderr)
        sys.exit(2)
    reps = 5
    if "--reps" in sys.argv:
        reps = int(sys.argv[sys.argv.index("--reps") + 1])
    schemas = SCHEMAS
    if "--schema" in sys.argv:
        schemas = [sys.argv[sys.argv.index("--schema") + 1]]
    db = "postgres"
    if "--db" in sys.argv:
        db = sys.argv[sys.argv.index("--db") + 1]

    for s in schemas:
        print(f"[{MODEL_NAME}] {s}/{db} x{reps}", flush=True)
        puml = _find_puml(s)
        if not puml:
            print(f"[skip] sin PUML para {s}", file=sys.stderr)
            continue
        chain = _build_chain("llm_only", None, puml)
        run_cell(chain, s, db, reps)
    sys.exit(0)


if __name__ == "__main__":
    main()