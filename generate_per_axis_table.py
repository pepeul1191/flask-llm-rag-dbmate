#!/usr/bin/env python3
"""
generate_per_axis_table.py
Genera per_axis_table.tex con las 4 per-axis accuracies
(name, column, data_type, primary_key) por LLM y por modo.

Uso:
    python3 generate_per_axis_table.py \
        --csv runs/summary.csv \
        --metrics-dir tmp/archive \
        --output per_axis_table.tex

Salida:
    per_axis_table.tex  (en el current working directory, o en --output)
"""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict

MODES = ["llm_only", "rag", "rag_validation"]

# (short, JSON keys a probar en orden)
PER_AXIS = [
    ("name", "table_name_accuracy", "table_name_acc", "name_accuracy"),
    ("col",  "column_accuracy",     "column_acc",     "col_accuracy"),
    ("type", "data_type_accuracy",  "data_type_acc",  "type_accuracy"),
    ("pk",   "primary_key_accuracy","primary_key_acc","pk_accuracy"),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default="runs/summary.csv",
                    help="CSV con columnas llm, schema, db, mode, _source, status")
    ap.add_argument("--metrics-dir", default="tmp/archive",
                    help="Directorio donde están los metrics_*.json")
    ap.add_argument("--output", default="per_axis_table.tex",
                    help="Archivo .tex de salida (relativo al cwd)")
    args = ap.parse_args()

    # ------------------------------------------------------------------
    # 1. Leer el CSV y construir índice _source -> (llm, mode)
    # ------------------------------------------------------------------
    if not os.path.exists(args.csv):
        sys.exit(f"⚠️  No existe el CSV: {args.csv}")

    index = {}
    skipped_missing = 0
    skipped_mode = 0
    with open(args.csv, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            src    = (row.get("_source") or "").strip()
            llm    = (row.get("llm")     or "").strip()
            mode   = (row.get("mode")    or "").strip()
            status = (row.get("status")  or "").strip()

            if not src or not llm:
                continue
            if mode not in MODES:
                skipped_mode += 1
                continue
            if src == "MISSING" or status == "missing_metrics":
                skipped_missing += 1
                continue

            index[src] = (llm, mode)

    print(f"CSV leído: {len(index)} filas válidas  "
          f"(saltadas: {skipped_missing} MISSING, {skipped_mode} modo inválido)")

    # ------------------------------------------------------------------
    # 2. Leer cada JSON y acumular per-axis
    # ------------------------------------------------------------------
    data = defaultdict(list)
    missing = []
    for src, (llm, mode) in index.items():
        path = os.path.join(args.metrics_dir, src)
        if not os.path.exists(path):
            # Búsqueda recursiva como fallback
            found = None
            for root, _, files in os.walk(args.metrics_dir):
                if src in files:
                    found = os.path.join(root, src)
                    break
            path = found
        if not path or not os.path.exists(path):
            missing.append(src)
            continue

        try:
            with open(path, encoding="utf-8") as fh:
                m = json.load(fh)
        except Exception as e:
            print(f"⚠️  Error leyendo {path}: {e}")
            missing.append(src)
            continue

        row = {}
        for short, *keys in PER_AXIS:
            row[short] = next(
                (m[k] for k in keys if k in m and m[k] is not None),
                None
            )
        data[(llm, mode)].append(row)

    n_processed = sum(len(v) for v in data.values())
    print(f"JSON procesados: {n_processed}, faltantes: {len(missing)}")
    if missing:
        for s in missing:
            print(f"  - {s}")

    if not data:
        sys.exit("❌ No se extrajo ninguna fila. Revisa rutas y nombres de claves.")

    # ------------------------------------------------------------------
    # 3. Calcular medias por (llm, mode)
    # ------------------------------------------------------------------
    result = {}
    for (llm, mode), rows in data.items():
        result[(llm, mode)] = {"n": len(rows)}
        for short, *_ in PER_AXIS:
            vals = [r[short] for r in rows if r[short] is not None]
            result[(llm, mode)][short] = (
                round(sum(vals) / len(vals), 4) if vals else None
            )

    # ------------------------------------------------------------------
    # 4. Generar LaTeX
    # ------------------------------------------------------------------
    llms = sorted(set(k[0] for k in result))
    out_path = os.path.abspath(args.output)

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("% per_axis_table.tex — generado automáticamente por "
                 "generate_per_axis_table.py\n")
        fh.write("% No editar a mano; volver a ejecutar el script.\n\n")
        fh.write("\\begin{table}[htbp]\n")
        fh.write("\\centering\n")
        fh.write("\\caption{Per-axis accuracies by LLM and execution mode. "
                 "Values are means over the five schemas and three database "
                 "backends. $A_{\\mathrm{name}}$ = name accuracy; "
                 "$A_{\\mathrm{col}}$ = column accuracy; "
                 "$A_{\\mathrm{type}}$ = data-type accuracy; "
                 "$A_{\\mathrm{pk}}$ = primary-key accuracy.}\n")
        fh.write("\\label{tab:per_axis}\n")
        fh.write("\\footnotesize\n")
        fh.write("\\setlength{\\tabcolsep}{4pt}\n")
        fh.write("\\begin{tabular}{l l r r r r r}\n")
        fh.write("\\toprule\n")
        fh.write("LLM & Mode & $N$ & $A_{\\mathrm{name}}$ & "
                 "$A_{\\mathrm{col}}$ & $A_{\\mathrm{type}}$ & "
                 "$A_{\\mathrm{pk}}$ \\\\\n")
        fh.write("\\midrule\n")

        for llm in llms:
            first = True
            ldisp = llm.replace("_", "\\_")
            for mode in MODES:
                r = result.get((llm, mode))
                if not r:
                    continue
                lcell = f"\\texttt{{{ldisp}}}" if first else ""
                first = False

                def fmt(k):
                    v = r.get(k)
                    return f"{v:.3f}" if v is not None else "---"

                mode_tex = mode.replace("_", "\\_")
                fh.write(
                    f"{lcell} & \\texttt{{{mode_tex}}} & {r['n']} & "
                    f"{fmt('name')} & {fmt('col')} & "
                    f"{fmt('type')} & {fmt('pk')} \\\\\n"
                )
            fh.write("\\midrule\n")

        fh.write("\\bottomrule\n")
        fh.write("\\end{tabular}\n")
        fh.write("\\end{table}\n")

    # ------------------------------------------------------------------
    # 5. Reporte en consola
    # ------------------------------------------------------------------
    print(f"\n✅ Archivo generado: {out_path}\n")
    print(f"{'LLM':40s} {'Mode':15s} {'N':>3s}  "
          f"{'name':>6s} {'col':>6s} {'type':>6s} {'pk':>6s}")
    print("-" * 90)
    for k, v in sorted(result.items()):
        def f(x):
            return f"{x:.3f}" if x is not None else "  ---"
        print(f"{k[0]:40s} {k[1]:15s} {v['n']:3d}  "
              f"{f(v['name']):>6s} {f(v['col']):>6s} "
              f"{f(v['type']):>6s} {f(v['pk']):>6s}")


if __name__ == "__main__":
    main()