#!/usr/bin/env python3
"""Frecuencia de categorias de error estructural sobre las corridas validas.

Para cada corrida con status=ok en summary.csv, abre su
validation_report_*.json en tmp/archive/ y marca que categorias de
error estan presentes. Reporta el numero y porcentaje de corridas
afectadas por categoria, global y por modo.
"""
import json
import os
import sys

import pandas as pd

SUMMARY = "docs/summary.csv"
CANDIDATE_DIRS = ["./tmp/archive", "./tmp", "."]

CATEGORIES = [
    ("missing_tables",          lambda r: len(r.get("missing_tables", []))),
    ("extra_tables",            lambda r: len(r.get("extra_tables", []))),
    ("missing_columns",         lambda r: sum(len(v) for v in r.get("missing_columns", {}).values())),
    ("extra_columns",           lambda r: sum(len(v) for v in r.get("extra_columns", {}).values())),
    ("type_mismatches",         lambda r: sum(len(v) for v in r.get("type_mismatches", {}).values())),
    ("pk_mismatches",           lambda r: len(r.get("pk_mismatches", []))),
    ("fk_mismatches",           lambda r: sum(len(v.get("diffs", [])) for v in r.get("fk_mismatches", []))),
    ("nullability_mismatches",  lambda r: sum(len(v) for v in r.get("nullability_mismatches", {}).values())),
]


def find_file(fname):
    for d in CANDIDATE_DIRS:
        p = os.path.join(d, fname)
        if os.path.isfile(p):
            return p
    return None


def main():
    df = pd.read_csv(SUMMARY)
    ok = df[df["status"] == "ok"].copy()
    print(f"Corridas validas: {len(ok)}")

    rows, missing = [], 0
    for _, row in ok.iterrows():
        src = row.get("_source")
        vpath = find_file(str(src).replace("metrics_", "validation_report_", 1))
        if vpath is None:
            missing += 1
            continue
        with open(vpath, encoding="utf-8") as f:
            rep = json.load(f)
        rec = {"llm": row["llm"], "schema": row["schema"],
               "db": row["db"], "mode": row["mode"]}
        for name, fn in CATEGORIES:
            rec[name] = fn(rep)
        rows.append(rec)

    freq = pd.DataFrame(rows)
    print(f"Reportes leidos: {len(freq)}/{len(ok)} (faltantes: {missing})\n")

    cats = [c for c, _ in CATEGORIES]
    print("=== Global (corridas con al menos un error de la categoria) ===")
    for c in cats:
        n = (freq[c] > 0).sum()
        tot = int(freq[c].sum())
        print(f"  {c:26s} {n:3d}/166 corridas ({n/166*100:5.1f}%)   unidades: {tot}")

    print("\n=== Por modo (% de corridas afectadas) ===")
    g = freq.groupby("mode")[cats].apply(lambda x: (x > 0).mean() * 100).round(1)
    print(g.to_string())

    print("\n=== Por LLM (% de corridas afectadas) ===")
    g2 = freq.groupby("llm")[cats].apply(lambda x: (x > 0).mean() * 100).round(1)
    print(g2.to_string())


if __name__ == "__main__":
    sys.exit(main())