#!/usr/bin/env python3
"""
run_executability.py — Executability and rollback-consistency experiment
(Reviewer 4, Comment 2).

Regenerates the deterministic (canonical, LLM-free) migrations for the
15 schema-engine configurations with ai/services/puml2sql.py, applies them
to scratch databases with DBMate (`up`, creating tables in foreign-key
dependency order), verifies the created tables and foreign keys, rolls the
migration set fully back (`down`), and verifies that no user objects remain.

No LLM is involved: this script exercises only the deterministic generator
and DBMate. Runtime is minutes.

Destination in the repository: <repo_root>/run_executability.py

Requirements:
  - dbmate binary on PATH          (https://github.com/amacneil/dbmate)
  - python driver per engine:
      sqlite   -> stdlib sqlite3 (nothing to install)
      mysql    -> pymysql            (pip install pymysql)
      postgres -> psycopg (v3) or psycopg2 (pip install "psycopg[binary]")

Connection parameters (environment variables, defaults shown):
  EXEC_MYSQL_URL     mysql://root:root@127.0.0.1:3306
  EXEC_POSTGRES_URL  postgres://postgres:postgres@127.0.0.1:5432
  EXEC_SQLITE_DIR    exec_runs   (directory for the scratch .db files)
The database name is always exec_<schema> (mysql/postgres) or
<EXEC_SQLITE_DIR>/exec_<schema>.db (sqlite); it is dropped at the end
unless --keep is passed.

Exit codes:
  0  all configurations OK (or successful dry-run/consolidate)
  1  at least one configuration failed
  2  environment/patch guard (puml2sql.py not found or wrong interface)
  3  python driver for a requested engine is missing
  4  dbmate binary not found
"""

import argparse
import datetime as _dt
import importlib
import importlib.util
import inspect
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import textwrap
import time
import urllib.parse

# ---------------------------------------------------------------- constants

SCHEMAS = ["basico", "biblio", "innova", "northwind", "postulaciones"]
DBS = ["sqlite", "mysql", "postgres"]

REPORT_DIR = os.path.join("reports", "executability")
RUNS_DIR = "exec_runs"
CONSOLIDATED_CSV = os.path.join("docs", "executability.csv")

MIGRATION_VERSION_BASE = 20261202000000  # dbmate file version prefix

PUML_CANDIDATES = [
    "data/{s}.puml",
    "data/schemas/{s}.puml",
    "puml/{s}.puml",
    "schemas/{s}.puml",
    "benchmarks/{s}.puml",
    "{s}.puml",
]

ROW = ("{schema:<13} {db:<9} {up:<6} {tables:<10} {fks:<9} "
       "{down:<6} {residual:<9} {secs:<7}")

# ---------------------------------------------------------------- guards


def _load_generator():
    """Import generate_migration from ai/services/puml2sql.py (guard rc=2)."""
    try:
        mod = importlib.import_module("ai.services.puml2sql")
    except ImportError as e:
        print("[guard] No se encontró ai/services/puml2sql.py "
              f"({e}). Ejecuta desde la raíz del repositorio.")
        sys.exit(2)
    fn = getattr(mod, "generate_migration", None)
    if not callable(fn):
        fns = [n for n in dir(mod)
               if callable(getattr(mod, n)) and not n.startswith("_")]
        print("[guard] ai/services/puml2sql.py no expone "
              "'generate_migration'. Callables disponibles: "
              f"{fns}. Ajusta la importación en _load_generator().")
        sys.exit(2)
    return fn


def _call_generator(fn, puml_path, db_type):
    """Adaptive call to generate_migration (tolerates param naming)."""
    params = list(inspect.signature(fn).parameters)
    # 1) canonical keyword names used in this repo
    for kw in ({"puml_file": puml_path, "db_type": db_type},
               {"puml_path": puml_path, "db_type": db_type},
               {"puml_file": puml_path, "db": db_type},
               {"puml_path": puml_path, "engine": db_type}):
        if set(kw).issubset(params):
            return fn(**kw)
    # 2) positional fallback
    try:
        return fn(puml_path, db_type)
    except TypeError:
        pass
    print(f"[guard] No pude llamar generate_migration{tuple(params)} "
          "con (puml, db_type). Ajusta _call_generator().")
    sys.exit(2)


def _check_drivers(dbs):
    """Fail fast (rc=3) if a requested engine lacks a python driver."""
    missing = []
    if "mysql" in dbs:
        if importlib.util.find_spec("pymysql") is None and \
           importlib.util.find_spec("mysql.connector") is None:
            missing.append("mysql -> pip install pymysql")
    if "postgres" in dbs:
        if importlib.util.find_spec("psycopg") is None and \
           importlib.util.find_spec("psycopg2") is None:
            missing.append("postgres -> pip install \"psycopg[binary]\"")
    if missing:
        print("[guard] Faltan drivers python:")
        for m in missing:
            print(f"  - {m}")
        sys.exit(3)


# ------------------------------------------------------- puml / migrations


def find_puml(schema):
    """Locate the PUML file for a schema (common layouts + glob fallback)."""
    for pat in PUML_CANDIDATES:
        p = pat.format(s=schema)
        if os.path.isfile(p):
            return p
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in
                   ("venv", ".venv", "node_modules", ".git", "tmp",
                    RUNS_DIR, "runs", "runs2", "runs3")]
        if f"{schema}.puml" in files:
            return os.path.join(root, f"{schema}.puml")
    return None


def _extract_create_tables(text):
    """Extract (table_name, full CREATE TABLE statement) with paren balance."""
    stmts = []
    for m in re.finditer(
            r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"'`]?(\w+)[\"'`]?"
            r"\s*\(", text, re.IGNORECASE):
        start = m.start()
        i = m.end() - 1          # position of '('
        depth = 0
        j = i
        while j < len(text):
            if text[j] == "(":
                depth += 1
            elif text[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        k = j + 1
        while k < len(text) and text[k] != ";":
            k += 1
        stmts.append((m.group(1), text[start:k + 1].strip()))
    return stmts


def _extract_drops(text):
    """Map table name -> DROP statement found in the text."""
    drops = {}
    for m in re.finditer(
            r"DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?[\"'`]?(\w+)[\"'`]?\s*;?",
            text, re.IGNORECASE):
        drops[m.group(1).lower()] = m.group(0).strip()
    return drops


def split_blocks(sql_text):
    """Normalize generator output to a list of per-table migrate blocks.

    Handles both layouts:
      (a) one '-- migrate:up/down' block per table;
      (b) a single up block holding every CREATE TABLE and a single down
          block holding every DROP TABLE (blocks are synthesized per table).
    """
    parts = re.split(r"(?=--\s*migrate:up)", sql_text, flags=re.IGNORECASE)
    raw = [p.strip() for p in parts
           if p.strip() and re.search(r"--\s*migrate:up", p, re.I)]
    if len(raw) > 1:
        return raw
    # single block (or no markers at all): rebuild per-table blocks
    text = raw[0] if raw else sql_text
    halves = re.split(r"--\s*migrate:down", text, maxsplit=1,
                      flags=re.IGNORECASE)
    up_text = halves[0]
    down_text = halves[1] if len(halves) > 1 else ""
    drops = _extract_drops(down_text)
    blocks = []
    for table, create in _extract_create_tables(up_text):
        drop = drops.get(table.lower(), f"DROP TABLE IF EXISTS {table};")
        blocks.append(f"-- migrate:up\n\n{create}\n\n"
                      f"-- migrate:down\n\n{drop}")
    return blocks


def block_table(block):
    m = re.search(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
                  r"[\"'`]?(\w+)[\"'`]?", block, re.IGNORECASE)
    return m.group(1) if m else None


def block_refs(block):
    """Tables referenced by FOREIGN KEY clauses inside the up block."""
    up = re.split(r"--\s*migrate:down", block, flags=re.IGNORECASE)[0]
    return [t for t in re.findall(r"REFERENCES\s+[\"'`]?(\w+)[\"'`]?",
                                  up, re.IGNORECASE)]


def topo_order(blocks):
    """Order blocks so referenced tables are created first (Kahn)."""
    info = []
    for b in blocks:
        t = block_table(b)
        refs = [r for r in block_refs(b) if r != t]  # ignore self-FK
        info.append({"table": t, "refs": refs, "block": b})
    done, ordered = set(), []
    remaining = info[:]
    while remaining:
        ready = [x for x in remaining
                 if all(r in done or r not in
                        {y["table"] for y in info} for r in x["refs"])]
        if not ready:  # cycle: keep stable order, FKs are enforced anyway
            ready = remaining[:]
        for x in ready:
            ordered.append(x)
            done.add(x["table"])
            remaining.remove(x)
    return ordered


def write_migration_files(ordered, migrations_dir):
    os.makedirs(migrations_dir, exist_ok=True)
    files = []
    for i, x in enumerate(ordered, start=1):
        name = f"{MIGRATION_VERSION_BASE + i}_{x['table']}.sql"
        path = os.path.join(migrations_dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(x["block"].rstrip() + "\n")
        files.append(name)
    return files

# ------------------------------------------------------------------ dbmate


def dbmate_url(schema, db):
    if db == "sqlite":
        d = os.environ.get("EXEC_SQLITE_DIR", RUNS_DIR)
        os.makedirs(d, exist_ok=True)
        path = os.path.abspath(os.path.join(d, f"exec_{schema}.db"))
        return "sqlite://" + path, path
    base = os.environ.get(
        "EXEC_MYSQL_URL" if db == "mysql" else "EXEC_POSTGRES_URL",
        "mysql://root:root@127.0.0.1:3306" if db == "mysql"
        else "postgres://postgres:postgres@127.0.0.1:5432")
    u = urllib.parse.urlsplit(base)
    url = urllib.parse.urlunsplit(
        (u.scheme, u.netloc, f"/exec_{schema}", u.query, u.fragment))
    if db == "postgres" and "sslmode" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=disable"
    return url, None


def run_dbmate(url, args, cwd):
    cmd = ["dbmate", "--url", url,
           "--migrations-dir", os.path.join(cwd, "migrations")] + args
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       timeout=300)
    return p.returncode, (p.stdout + p.stderr).strip()

# --------------------------------------------------------------- verify DB


def _connect_mysql(url):
    u = urllib.parse.urlsplit(url)
    if importlib.util.find_spec("pymysql") is not None:
        import pymysql
        return pymysql.connect(host=u.hostname, port=u.port or 3306,
                               user=u.username, password=u.password or "",
                               database=u.path.lstrip("/")), "db"
    import mysql.connector  # type: ignore
    return mysql.connector.connect(
        host=u.hostname, port=u.port or 3306, user=u.username,
        password=u.password or "", database=u.path.lstrip("/")), "db"


def _connect_postgres(url):
    if importlib.util.find_spec("psycopg") is not None:
        import psycopg
        return psycopg.connect(url), "pg"
    import psycopg2  # type: ignore
    return psycopg2.connect(url), "pg"


def db_objects(url, db, sqlite_path=None):
    """Return (tables:set, fk_count:int) of user objects."""
    if db == "sqlite":
        con = sqlite3.connect(sqlite_path)
        cur = con.cursor()
        tables = {r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'")}
        tables.discard("schema_migrations")
        fks = sum(len(list(cur.execute(f'PRAGMA foreign_key_list("{t}")')))
                  for t in tables)
        con.close()
        return tables, fks
    if db == "mysql":
        con, _ = _connect_mysql(url)
        cur = con.cursor()
        cur.execute("SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = DATABASE()")
        tables = {r[0] for r in cur.fetchall()}
        tables.discard("schema_migrations")
        cur.execute("SELECT COUNT(*) FROM information_schema."
                    "table_constraints WHERE constraint_schema = DATABASE()"
                    " AND constraint_type = 'FOREIGN KEY'")
        fks = cur.fetchone()[0]
        con.close()
        return tables, fks
    con, _ = _connect_postgres(url)
    cur = con.cursor()
    cur.execute("SELECT tablename FROM pg_catalog.pg_tables "
                "WHERE schemaname = 'public'")
    tables = {r[0] for r in cur.fetchall()}
    tables.discard("schema_migrations")
    cur.execute("SELECT COUNT(*) FROM pg_constraint c "
                "JOIN pg_namespace n ON n.oid = c.connamespace "
                "WHERE n.nspname = 'public' AND c.contype = 'f'")
    fks = cur.fetchone()[0]
    con.close()
    return tables, fks

# -------------------------------------------------------------- one config


def run_config(fn, schema, db, dry_run=False, keep=False):
    t0 = time.time()
    rep = {"schema": schema, "db": db, "ts": _dt.datetime.now().isoformat()}

    puml = find_puml(schema)
    rep["puml"] = puml
    if not puml:
        rep.update(ok=False, error=f"PUML no encontrado para {schema}")
        return rep

    sql = _call_generator(fn, puml, db)
    schema_obj = None
    if (isinstance(sql, tuple) and len(sql) == 2
            and hasattr(sql[1], "tables")):
        # firma real del repo: (bloque_dbmate, schema_esperado)
        sql, schema_obj = sql
    elif isinstance(sql, dict):
        sql = "\n".join(str(v) for v in sql.values())
    elif isinstance(sql, (list, tuple)):
        sql = "\n".join(str(v) for v in sql)
    blocks = split_blocks(str(sql))
    ordered = topo_order(blocks)
    if schema_obj is not None:
        # fuente autoritativa: el SchemaModel devuelto por el generador
        rep["expected_tables"] = [t.name for t in schema_obj.tables.values()]
        rep["expected_fks"] = sum(len(t.foreign_keys)
                                  for t in schema_obj.tables.values())
    else:
        rep["expected_tables"] = [x["table"] for x in ordered]
        rep["expected_fks"] = sum(len(x["refs"]) for x in ordered)
    rep["order"] = [x["table"] for x in ordered]

    url, sqlite_path = dbmate_url(schema, db)
    rep["url"] = re.sub(r"://[^@]*@", "://***@", url)  # hide credentials

    if dry_run:
        rep.update(ok=True, dry_run=True, n_blocks=len(blocks))
        return rep

    work = os.path.abspath(os.path.join(RUNS_DIR, f"{schema}_{db}"))
    shutil.rmtree(work, ignore_errors=True)
    migrations_dir = os.path.join(work, "migrations")
    files = write_migration_files(ordered, migrations_dir)
    rep["files"] = files

    # fresh database
    if db == "sqlite":
        if os.path.exists(sqlite_path):
            os.remove(sqlite_path)
    else:
        run_dbmate(url, ["drop"], work)   # ignore rc (may not exist)
        rc, out = run_dbmate(url, ["create"], work)
        if rc != 0:
            rep.update(ok=False, error=f"dbmate create: {out[-400:]}")
            return rep

    # ---- up
    rc, out = run_dbmate(url, ["up"], work)
    rep["up_rc"] = rc
    rep["up_log_tail"] = out[-600:]
    if rc == 0:
        created, fks = db_objects(url, db, sqlite_path)
        rep["created_tables"] = sorted(created)
        rep["created_fks"] = fks
        rep["tables_ok"] = created == set(rep["expected_tables"])
        rep["missing"] = sorted(set(rep["expected_tables"]) - created)
        rep["extra"] = sorted(created - set(rep["expected_tables"]))
    else:
        rep["tables_ok"] = False

    # ---- down (one dbmate down per applied file, newest first)
    down_steps, down_ok = 0, True
    if rc == 0:
        for _ in files:
            rcd, outd = run_dbmate(url, ["down"], work)
            if rcd != 0:
                down_ok = False
                rep["down_log_tail"] = outd[-600:]
                break
            down_steps += 1
    rep["down_steps"] = down_steps
    rep["down_ok"] = down_ok and down_steps == len(files)

    residual, _ = db_objects(url, db, sqlite_path) if rc == 0 else (set(), 0)
    rep["residual_tables"] = sorted(residual)
    rep["rollback_ok"] = rep["down_ok"] and not residual

    # cleanup
    if not keep:
        if db == "sqlite":
            if os.path.exists(sqlite_path):
                os.remove(sqlite_path)
        else:
            run_dbmate(url, ["drop"], work)

    rep["ok"] = bool(rc == 0 and rep["tables_ok"] and rep["rollback_ok"])
    rep["seconds"] = round(time.time() - t0, 1)

    os.makedirs(REPORT_DIR, exist_ok=True)
    with open(os.path.join(REPORT_DIR,
                           f"executability_{schema}_{db}.json"), "w",
              encoding="utf-8") as f:
        json.dump(rep, f, indent=2, ensure_ascii=False)
    return rep

# -------------------------------------------------------------- consolidate


def consolidate():
    rows = []
    if os.path.isdir(REPORT_DIR):
        for f in sorted(os.listdir(REPORT_DIR)):
            if f.endswith(".json"):
                with open(os.path.join(REPORT_DIR, f),
                          encoding="utf-8") as fh:
                    rows.append(json.load(fh))
    if not rows:
        print("[consolidate] no hay reportes en", REPORT_DIR)
        return 1
    os.makedirs(os.path.dirname(CONSOLIDATED_CSV), exist_ok=True)
    with open(CONSOLIDATED_CSV, "w", encoding="utf-8") as f:
        f.write("schema,db,up_ok,tables_created,tables_expected,"
                "fks_created,fks_expected,down_ok,residual,seconds\n")
        for r in rows:
            f.write(",".join(str(x) for x in [
                r["schema"], r["db"], int(r.get("up_rc", 1) == 0),
                len(r.get("created_tables", [])),
                len(r.get("expected_tables", [])),
                r.get("created_fks", ""), r.get("expected_fks", ""),
                int(bool(r.get("rollback_ok"))),
                len(r.get("residual_tables", [])),
                r.get("seconds", "")]) + "\n")
    ok = sum(1 for r in rows if r.get("ok"))
    print(f"[consolidate] {ok}/{len(rows)} configuraciones OK "
          f"-> {CONSOLIDATED_CSV}")
    return 0 if ok == len(rows) else 1

# --------------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--schema", action="append",
                    help="schema(s) a evaluar (repetible o coma)")
    ap.add_argument("--db", action="append",
                    help="motor(es) a evaluar (repetible o coma)")
    ap.add_argument("--dry-run", action="store_true",
                    help="solo genera y muestra orden; no ejecuta dbmate")
    ap.add_argument("--clean", action="store_true",
                    help="elimina reportes y scratch antes de correr")
    ap.add_argument("--keep", action="store_true",
                    help="conserva las bases scratch (no drop al final)")
    ap.add_argument("--consolidate", action="store_true",
                    help="solo consolida reportes -> docs/executability.csv")
    args = ap.parse_args()

    if args.consolidate:
        sys.exit(consolidate())

    def expand(vals, default):
        if not vals:
            return default
        out = []
        for v in vals:
            out.extend(x.strip() for x in v.split(",") if x.strip())
        return out

    schemas = expand(args.schema, SCHEMAS)
    dbs = expand(args.db, DBS)

    if shutil.which("dbmate") is None:
        print("[guard] 'dbmate' no está en PATH. Instálalo: "
              "https://github.com/amacneil/dbmate "
              "(p.ej. sudo curl -fsSL -o /usr/local/bin/dbmate "
              "https://github.com/amacneil/dbmate/releases/latest/"
              "download/dbmate-linux-amd64 && sudo chmod +x "
              "/usr/local/bin/dbmate)")
        sys.exit(4)
    _check_drivers(dbs)
    fn = _load_generator()

    if args.clean:
        shutil.rmtree(REPORT_DIR, ignore_errors=True)
        shutil.rmtree(RUNS_DIR, ignore_errors=True)

    print("=" * 60)
    print("EXECUTABILITY + ROLLBACK (deterministic migrations, no LLM)")
    print(f"Schemas: {schemas}\nDBs    : {dbs}")
    print("=" * 60)
    print(ROW.format(schema="Schema", db="DB", up="Up", tables="Tables",
                     fks="FKs", down="Down", residual="Residual",
                     secs="Secs"))

    fails = 0
    for s in schemas:
        for d in dbs:
            r = run_config(fn, s, d, dry_run=args.dry_run, keep=args.keep)
            if args.dry_run:
                print(f"{s:<13} {d:<9} blocks={r.get('n_blocks')} "
                      f"order={r.get('order')}")
                continue
            print(ROW.format(
                schema=s, db=d,
                up="OK" if r.get("up_rc") == 0 else "FAIL",
                tables=f"{len(r.get('created_tables', []))}/"
                       f"{len(r.get('expected_tables', []))}",
                fks=f"{r.get('created_fks', '-')}/{r.get('expected_fks', '-')}",
                down="OK" if r.get("down_ok") else "FAIL",
                residual=len(r.get("residual_tables", [])),
                secs=r.get("seconds", "-")))
            if not r.get("ok"):
                fails += 1
                if r.get("error"):
                    print("  error:", r["error"])
                elif r.get("up_rc") not in (0, None):
                    print("  dbmate up log (tail):")
                    print(textwrap.indent(r.get("up_log_tail", ""),
                                          "    "))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()  