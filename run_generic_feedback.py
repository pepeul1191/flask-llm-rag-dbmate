#!/usr/bin/env python3
"""
run_generic_feedback.py — Brazo de feedback generico para el experimento
equal-budget (responde a C4 del Reviewer 4: "retries without validator
feedback / with generic 'fix the errors' feedback").

Para cada una de las 52 configuraciones pareadas del experimento equal-budget
(summary2.csv), ejecuta el bucle de correccion con un mensaje de feedback
FIJO y sin contenido estructural, consumiendo exactamente N = 1 + iteraciones
generaciones (el mismo presupuesto que rag_validation consumio en esa
configuracion), y selecciona el mejor candidato con el mismo score del
validador (2*TA + 3*FK + 1*F1 + 5*Full).

Comparacion que habilita:
  random (sin seleccion, sin feedback) < best-of-N (seleccion, sin feedback)
  <= generic (seleccion + feedback sin contenido) vs. rag_validation
  (seleccion + feedback especifico)  =>  aisla el CONTENIDO del feedback.

Uso (desde la raiz del repo):
    export OLLAMA_MODEL=llama3.2:3b
    python3 run_generic_feedback.py --llm llama3.2:3b \
        --equal-budget docs/summary2.csv --schemas schemas/

Salida por run: reports/generic_feedback/{llm}_{schema}_{db}.json
Consolidado:    python3 run_generic_feedback.py --consolidate \
                    --equal-budget docs/summary2.csv
                -> docs/generic_feedback.csv
"""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from ai.main import _build_chain, _validate_structure  # noqa: E402
from ai.services.migration_generator import (  # noqa: E402
    generate_sql_migrations_with_rag,
)
from ai.services.ingestion import split_documents  # noqa: E402
from ai.services.vector_store import create_vector_db  # noqa: E402

GENERIC_MSG = (
    "The generated migration contains structural errors when compared "
    "against the conceptual model. Regenerate the complete migration "
    "fixing all structural errors."
)

REPORTS_DIR = os.path.join("reports", "generic_feedback")


def score(metrics):
    """Mismo score del bucle de correccion (ai/main.py::_score)."""
    if not metrics:
        return -1.0
    return (
        metrics.get("table_accuracy", 0) * 2.0
        + (metrics.get("foreign_key_accuracy") or 0) * 3.0
        + metrics.get("f1", 0)
        + metrics.get("full_schema_accuracy", 0) * 5.0
    )


def out_path(llm, schema, db):
    # nombre canonico: el CSV usa "llama3.2" y Ollama "llama3.2:3b"
    safe = llm.split(":")[0].replace("/", "_")
    return os.path.join(REPORTS_DIR, f"{safe}_{schema}_{db}.json")


def run_config(chain, puml_path, schema, db, budget):
    """Bucle con feedback generico consumiendo exactamente `budget` gens.

    Devuelve (metrics, n_api_errors). n_api_errors cuenta generaciones
    que fallaron a nivel API (modelo no disponible, red, etc.).
    """
    best = {"score": -1.0, "metrics": None}
    api_errors = 0
    for g in range(budget):
        extra = GENERIC_MSG if g > 0 else ""
        sql = generate_sql_migrations_with_rag(
            chain, db, puml_path, extra_instructions=extra
        )
        if not sql or str(sql).startswith("Error:"):
            api_errors += 1
            continue
        try:
            _, metrics = _validate_structure(
                puml_path, sql, db, verbose=False
            )
        except Exception:
            metrics = None
        sc = score(metrics)
        if sc > best["score"]:
            best = {"score": sc, "metrics": metrics}
    return best["metrics"], api_errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default=os.environ.get("OLLAMA_MODEL", ""))
    ap.add_argument("--equal-budget", default="docs/summary2.csv",
                    help="CSV del experimento equal-budget (52 filas)")
    ap.add_argument("--schemas", default="schemas",
                    help="carpeta con los .puml")
    ap.add_argument("--consolidate", action="store_true")
    args = ap.parse_args()

    with open(args.equal_budget, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 52:
        print(f"[aviso] {args.equal_budget} tiene {len(rows)} filas; "
              f"el equal-budget completo tiene 52. Verifica el archivo.")

    if args.consolidate:
        out = []
        for r in rows:
            p = out_path(r["llm"], r["schema"], r["db"])
            if not os.path.exists(p):
                continue
            with open(p) as f:
                m = json.load(f)["metrics"]
            out.append({
                "llm": r["llm"], "schema": r["schema"], "db": r["db"],
                "n": r["n"],
                "ta_rag": r["ta_rag"], "ta_rv": r["ta_rv"],
                "ta_random": r["ta_random"], "ta_bestof": r["ta_bestof"],
                "ta_generic": (m or {}).get("table_accuracy", 0.0),
                "fk_generic": (m or {}).get("foreign_key_accuracy"),
                "full_generic": (m or {}).get("full_schema_accuracy"),
            })
        if not out:
            sys.exit(f"No se encontraron JSONs en {REPORTS_DIR}; "
                     f"nada que consolidar todavia.")
        os.makedirs("docs", exist_ok=True)
        with open("docs/generic_feedback.csv", "w", newline="",
                  encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
            w.writeheader()
            w.writerows(out)
        print(f"{len(out)}/52 consolidadas -> docs/generic_feedback.csv")
        return

    if not args.llm:
        sys.exit("Indica el modelo con --llm o OLLAMA_MODEL")

    my_rows = [r for r in rows
               if r["llm"] == args.llm
               or r["llm"] == args.llm.split(":")[0]]
    if not my_rows:
        sys.exit(f"Sin filas para llm={args.llm} en {args.equal_budget} "
                 f"(llms presentes: {sorted({r['llm'] for r in rows})})")

    os.makedirs(REPORTS_DIR, exist_ok=True)
    import gc

    # agrupar por esquema (el CSV ya viene ordenado schema-mayor) para
    # liberar el vector store de cada esquema antes de crear el siguiente
    schemas_order = []
    for r in my_rows:
        if r["schema"] not in schemas_order:
            schemas_order.append(r["schema"])

    for schema in schemas_order:
        schema_rows = [r for r in my_rows if r["schema"] == schema]
        todo = [r for r in schema_rows
                if not os.path.exists(out_path(args.llm, r["schema"],
                                               r["db"]))]
        for r in schema_rows:
            if r not in todo:
                print(f"[skip] {args.llm} {r['schema']} {r['db']}")
        if not todo:
            continue

        puml_path = os.path.join(args.schemas, f"{schema}.puml")
        with open(puml_path, encoding="utf-8") as f:
            content = f.read()
        vdb = create_vector_db(split_documents(content, puml_path),
                               puml_path)
        chain = _build_chain("rag", vdb, puml_path)

        for r in todo:
            db, budget = r["db"], int(r["n"])
            print(f"[run] {args.llm} {schema} {db} (budget={budget})",
                  flush=True)
            metrics, api_errors = run_config(chain, puml_path, schema,
                                             db, budget)
            if api_errors == budget:
                print(f"  !! las {budget} generaciones fallaron a nivel "
                      f"API; NO se guarda JSON (reintenta luego)",
                      flush=True)
                continue
            with open(out_path(args.llm, schema, db), "w",
                      encoding="utf-8") as f:
                json.dump({"llm": args.llm, "schema": schema, "db": db,
                           "budget": budget, "metrics": metrics}, f,
                          indent=2)
            ta = (metrics or {}).get("table_accuracy")
            print(f"  -> TA_generic={ta}", flush=True)

        # liberar el vector store del esquema antes de pasar al siguiente
        del chain, vdb
        gc.collect()

    print("Listo. Consolida con --consolidate")


if __name__ == "__main__":
    main()