#!/usr/bin/env python3
"""
run_fp_suite_ext.py — False-positive suite extension (Reviewer 4, Comment 5i).

Adds two semantically-equivalent variant families to the existing
60-case false-positive suite, per schema-engine configuration:
  (e) dialect-specific auto-increment forms
      (postgres: SERIAL NOT NULL; mysql: AUTO_INCREMENT;
       sqlite: inline INTEGER PRIMARY KEY AUTOINCREMENT)
  (f) engine-specific quoted identifiers
      (postgres/sqlite: "double quotes"; mysql: `backticks`)

For each configuration the canonical DDL is regenerated with
ai/services/puml2sql.py, rewritten into each variant, re-parsed with
ai/services/sql_parser.py and compared against the expected SchemaModel
with ai/services/structural_validator.py. A false positive is any
variant where the validator reports a mismatch.

No LLM. Runtime: seconds. Destination: <repo_root>/run_fp_suite_ext.py
Exit codes: 0 = 30/30 accepted (zero false positives), 1 = some FP,
2 = PUML not found.
"""
import os
import re
import sys

from ai.services.puml2sql import generate_migration, _topo_sort
from ai.services.sql_parser import parse_sql_schema
from ai.services.structural_validator import validate_schema

SCHEMAS = ["basico", "biblio", "innova", "northwind", "postulaciones"]
DBS = ["sqlite", "mysql", "postgres"]

PUML_CANDIDATES = [
    "data/{s}.puml", "data/schemas/{s}.puml", "puml/{s}.puml",
    "schemas/{s}.puml", "benchmarks/{s}.puml", "{s}.puml",
]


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


# ---------------------------------------------------------- variant (e)

def variant_autoincrement(ddl: str, schema, db_type: str) -> str:
    """Rewrite the first single-column-PK table to the dialect's
    auto-increment form. Tables with composite PKs are left untouched
    (no auto-increment form exists for them)."""
    for table in _topo_sort(schema):
        pks = [c for c in table.columns.values() if c.is_pk]
        if len(pks) != 1:
            continue
        pk = pks[0]
        int_type = {"sqlite": "INTEGER", "mysql": "INT",
                    "postgres": "INTEGER"}[db_type]
        col_line = f"  {pk.name} {int_type} NOT NULL"
        if col_line not in ddl:
            continue
        if db_type == "postgres":
            new_line = f"  {pk.name} SERIAL NOT NULL"
            return ddl.replace(col_line, new_line, 1)
        if db_type == "mysql":
            new_line = f"  {pk.name} INT NOT NULL AUTO_INCREMENT"
            return ddl.replace(col_line, new_line, 1)
        # sqlite: AUTOINCREMENT requires the inline INTEGER PRIMARY KEY form;
        # the table-level PRIMARY KEY line must be dropped for this table.
        new_line = f"  {pk.name} INTEGER PRIMARY KEY AUTOINCREMENT"
        out = ddl.replace(col_line, new_line, 1)
        out = re.sub(r",\n  PRIMARY KEY \(" + re.escape(pk.name) + r"\)",
                     "", out, count=1)
        return out
    return ddl  # no single-column PK table: variant equals canonical


# ---------------------------------------------------------- variant (f)

def variant_quoted(ddl: str, schema, db_type: str) -> str:
    """Quote every identifier with the engine's quote character."""
    q = "`" if db_type == "mysql" else '"'
    names = set()
    for t in schema.tables.values():
        names.add(t.name)
        for c in t.columns.values():
            names.add(c.name)
    out = ddl
    for n in sorted(names, key=len, reverse=True):
        out = re.sub(rf"\b{re.escape(n)}\b", lambda m: f"{q}{m.group(0)}{q}",
                     out)
    return out


# ------------------------------------------------------------------ main

def main():
    cases, fps = 0, 0
    print(f"{'Schema':<14}{'DB':<10}{'Variant':<16}{'Accepted'}")
    for s in SCHEMAS:
        puml = find_puml(s)
        if not puml:
            print(f"{s}: PUML no encontrado")
            sys.exit(2)
        for db in DBS:
            block, expected = generate_migration(puml, db)
            up = block.split("-- migrate:down")[0]
            up = up.replace("-- migrate:up", "").strip()
            for vname, vtext in (("auto_increment",
                                  variant_autoincrement(up, expected, db)),
                                 ("quoted_identifiers",
                                  variant_quoted(up, expected, db))):
                parsed = parse_sql_schema(vtext, db)
                rep = validate_schema(expected, parsed)
                cases += 1
                ok = rep.is_valid
                if not ok:
                    fps += 1
                print(f"{s:<14}{db:<10}{vname:<16}{ok}")
                if not ok:
                    print("   ", rep.summary().replace("\n", "\n    "))
    print("=" * 55)
    print(f"{cases - fps}/{cases} variants accepted "
          f"(false positives: {fps})")
    sys.exit(1 if fps else 0)


if __name__ == "__main__":
    main()