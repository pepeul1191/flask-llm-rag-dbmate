#!/usr/bin/env python3
"""Verifica si alguna corrida con full_schema = 1.0 contiene unidades
estructurales inesperadas (tablas/columnas/FKs extra, nullability).

Lee summary.csv, localiza cada metrics_*.json via columna _source en
tmp/archive/ y el validation_report_*.json hermano (mismo base).
"""
import json
import os
import sys

import pandas as pd

SUMMARY = "docs/summary.csv"
CANDIDATE_DIRS = ["./tmp/archive", "./tmp", "."]


def find_file(fname):
    for d in CANDIDATE_DIRS:
        p = os.path.join(d, fname)
        if os.path.isfile(p):
            return p
    return None


def main():
    df = pd.read_csv(SUMMARY)
    perfect = df[df["full_schema"] == 1.0]
    print(f"Corridas con full_schema = 1.0 en summary.csv: {len(perfect)}")

    found, missing = 0, 0
    contaminated = []

    for _, row in perfect.iterrows():
        src = row.get("_source")
        if not isinstance(src, str) or not src:
            missing += 1
            continue
        mpath = find_file(src)
        if mpath is None:
            missing += 1
            print(f"  [no encontrado] {src}")
            continue
        found += 1

        with open(mpath, encoding="utf-8") as f:
            metrics = json.load(f)
        counts = metrics.get("counts", {})
        extra_t = counts.get("extra_tables", 0)
        extra_c = counts.get("extra_columns", 0)

        # Reporte hermano: mismo base, prefijo validation_report_
        vname = src.replace("metrics_", "validation_report_", 1)
        vpath = find_file(vname)
        fk_extra = 0
        null_mism = 0
        if vpath:
            with open(vpath, encoding="utf-8") as f:
                vrep = json.load(f)
            for diff in vrep.get("fk_mismatches", []):
                fk_extra += sum(1 for d in diff.get("diffs", []) if "extra" in d)
            null_mism = sum(
                len(v) for v in vrep.get("nullability_mismatches", {}).values()
            )
            # Los counts del reporte mandan si existen
            extra_t = len(vrep.get("extra_tables", [])) or extra_t
            extra_c = sum(len(v) for v in vrep.get("extra_columns", {}).values()) or extra_c

        total_extra = extra_t + extra_c + fk_extra + null_mism
        if total_extra > 0:
            contaminated.append({
                "source": src,
                "llm": row["llm"], "schema": row["schema"],
                "db": row["db"], "mode": row["mode"],
                "extra_tables": extra_t,
                "extra_columns": extra_c,
                "extra_fks": fk_extra,
                "nullability_mismatches": null_mism,
            })

    print(f"Reportes localizados: {found}/{len(perfect)} (faltantes: {missing})")
    print(f"Corridas perfectas CON unidades inesperadas: {len(contaminated)}")
    for c in contaminated:
        print(" ", c)

    if not contaminated and found == len(perfect):
        print("\nCONCLUSION: ninguna corrida con full_schema = 1.0 contiene "
              "unidades inesperadas. La metrica es empiricamente segura "
              "a posteriori en este corpus.")


if __name__ == "__main__":
    sys.exit(main())