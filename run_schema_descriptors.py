#!/usr/bin/env python3
"""
run_schema_descriptors.py — Descriptor de complejidad estructural por esquema.

Extrae descriptores medibles de los .puml del benchmark usando el parser real
del pipeline (ai.services.puml_parser.parse_puml_schema), para responder a la
observacion C9 del revisor (complejidad caracterizada con descriptores, no solo
conteo de tablas).

Uso (desde la raiz del repo):
    python3 run_schema_descriptors.py [directorio_con_puml]

Salida:
    docs/schema_descriptors.csv  +  tabla impresa en consola

Descriptores por esquema:
    tables, columns, fk_edges, fk_constraints, fk_density,
    composite_pk_tables, junction_tables, self_refs,
    inheritance_relations, inheritance_depth, fk_chain_depth, max_fks_per_table

Notas de definicion:
  - fk_edges: entradas FK tal como las emite el parser (una por columna).
  - fk_constraints: FKs agrupadas por (tabla, tabla_referenciada, columnas);
    una FK compuesta cuenta como una sola restriccion.
  - junction_table: tabla con >=2 FKs cuyas columnas PK son todas columnas FK
    (patron N:M puro).
  - inheritance: flechas <|-- / --|> del texto .puml (la herencia es un
    constructo del modelo conceptual, no del SchemaModel relacional).
  - fk_chain_depth: camino de dependencia FK mas largo (tabla -> ref_table).
"""
import csv
import glob
import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from ai.services.puml_parser import parse_puml_schema  # noqa: E402

SCHEMAS = ["basico", "biblio", "northwind", "innova", "postulaciones"]
OUT_CSV = os.path.join("docs", "schema_descriptors.csv")


def inheritance_info(content: str):
    """Cuenta relaciones de generalizacion y profundidad maxima de herencia."""
    edges = []  # (parent, child)
    for m in re.finditer(r'"?(\w+)"?\s*<\|[-.]+\s*"?(\w+)"?', content):
        edges.append((m.group(1), m.group(2)))
    for m in re.finditer(r'"?(\w+)"?\s*[-.]+\|>\s*"?(\w+)"?', content):
        edges.append((m.group(2), m.group(1)))
    children = {}
    for parent, child in edges:
        children.setdefault(parent, []).append(child)

    def depth(node, seen):
        if node in seen:
            return 0
        seen = seen | {node}
        return 1 + max((depth(c, seen) for c in children.get(node, [])), default=0)

    max_depth = max((depth(p, set()) for p in children), default=0)
    return len(edges), max_depth


def fk_chain_depth(tables: dict) -> int:
    """Longitud de la cadena de dependencias FK mas larga (self-refs ignoradas)."""
    deps = {name: {fk.ref_table.lower() for fk in t.foreign_keys
                   if fk.ref_table.lower() != name}
            for name, t in tables.items()}

    def longest(node, seen):
        if node in seen:
            return 0
        seen = seen | {node}
        return 1 + max((longest(d, seen) for d in deps.get(node, ()) if d in deps),
                       default=0)

    return max((longest(n, set()) for n in deps), default=0)


def describe(puml_path: str) -> dict:
    schema = parse_puml_schema(puml_path)
    with open(puml_path, "r", encoding="utf-8") as f:
        content = f.read()

    tables = schema.tables
    n_tables = len(tables)
    n_columns = sum(len(t.columns) for t in tables.values())
    fk_edges = sum(len(t.foreign_keys) for t in tables.values())

    # FK constraints: agrupar por (tabla, ref_table, columnas ordenadas)
    grouped = set()
    for t in tables.values():
        by_ref = {}
        for fk in t.foreign_keys:
            by_ref.setdefault(fk.ref_table.lower(), []).append(fk.column.lower())
        for ref, cols in by_ref.items():
            grouped.add((t.name.lower(), ref, tuple(sorted(cols))))
    fk_constraints = len(grouped)

    composite_pk = 0
    junctions = 0
    self_refs = 0
    max_fks = 0
    for t in tables.values():
        pk_cols = {c.name.lower() for c in t.columns.values() if c.is_pk}
        fk_cols = {fk.column.lower() for fk in t.foreign_keys}
        if len(pk_cols) > 1:
            composite_pk += 1
        if len(t.foreign_keys) >= 2 and pk_cols and pk_cols <= fk_cols:
            junctions += 1
        self_refs += sum(1 for fk in t.foreign_keys
                         if fk.ref_table.lower() == t.name.lower())
        max_fks = max(max_fks, len(t.foreign_keys))

    inh_rel, inh_depth = inheritance_info(content)

    return {
        "schema": os.path.splitext(os.path.basename(puml_path))[0],
        "tables": n_tables,
        "columns": n_columns,
        "fk_edges": fk_edges,
        "fk_constraints": fk_constraints,
        "fk_density": round(fk_constraints / n_tables, 2) if n_tables else 0,
        "composite_pk_tables": composite_pk,
        "junction_tables": junctions,
        "self_refs": self_refs,
        "inheritance_relations": inh_rel,
        "inheritance_depth": inh_depth,
        "fk_chain_depth": fk_chain_depth(tables),
        "max_fks_per_table": max_fks,
    }


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    found = {}
    for path in glob.glob(os.path.join(root, "**", "*.p*uml"), recursive=True):
        name = os.path.splitext(os.path.basename(path))[0].lower()
        if name in SCHEMAS and "tmp" not in path.lower():
            found[name] = path
    missing = [s for s in SCHEMAS if s not in found]
    if missing:
        print(f"[aviso] no se encontraron .puml para: {missing}")

    rows = [describe(found[s]) for s in SCHEMAS if s in found]

    os.makedirs("docs", exist_ok=True)
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    cols = list(rows[0].keys())
    print(" | ".join(cols))
    for r in rows:
        print(" | ".join(str(r[c]) for c in cols))
    print(f"\nCSV escrito en {OUT_CSV}")

    # chequeo de consistencia con el paper (postulaciones = 27 FKs)
    for r in rows:
        if r["schema"] == "postulaciones":
            tag = "OK" if r["fk_constraints"] == 27 or r["fk_edges"] == 27 else "REVISAR"
            print(f"[{tag}] postulaciones: fk_edges={r['fk_edges']}, "
                  f"fk_constraints={r['fk_constraints']} (el paper reporta 27)")


if __name__ == "__main__":
    main()