
#!/usr/bin/env python3
"""
run_execution_feedback.py — Reviewer 4 / Comment 1: execution-feedback
baseline (RAG with sandbox execution and retry, as in flores2025) and a
hybrid of execution plus structural checking.

Same-session controlled experiment (default: llama3.2, SQLite dialect,
5 schemas x 4 arms x EF_REPS=3 repetitions = 60 runs):

    rag            : single-pass RAG generation (reference, no feedback)
    exec_feedback  : generate -> execute on a FRESH in-memory SQLite ->
                     on engine error, feed the error back -> regenerate
                     (up to EF_MAX_ATTEMPTS=3 attempts; stops at first
                     successful execution)
    hybrid         : same loop, but the feedback combines the structural
                     validator report AND the engine error; stops when the
                     candidate executes AND passes structural validation;
                     final candidate selected by the harness weighted score
    rag_validation : the paper's structural correction loop
                     (ai.main._generate_with_correction), same-session
                     comparator

All arms share the identical RAG chain (K=5), prompt, temperature and
first-generation entry point (ai.main._generate_migrations), so the only
difference is the feedback source. Execution uses sqlite3 ':memory:'
databases: no server, no state, fully disposable by construction.

Output:
  - one JSON per config in reports/execution_feedback/ (resumable; nothing
    is written when no LLM call succeeded)
  - --consolidate -> docs/execution_feedback_<model>.csv + per-arm summary

Configuration (env vars):
  EF_MODEL        Ollama tag   (default: llama3.2)
  EF_REPS         repetitions  (default: 3)
  EF_DB           dialect      (default: sqlite — matches the engine used)
  EF_ARMS         comma list   (default: rag,exec_feedback,hybrid,rag_validation)
  EF_SCHEMAS      comma list   (default: the five schemas)
  EF_PUML_<NAME>  explicit path override (default folder: schemas/)
  EF_MAX_ATTEMPTS loop budget  (default: 3, parity with max_iter of the paper)
  EF_SLEEP        seconds between configs (default: 0)
  EF_TIMEOUT      per-call timeout, s (default: 1200)
  OLLAMA_NUM_CTX  context window (default: 4096, as in the paper)

Usage:
  python3 run_execution_feedback.py                 # run grid (resumable)
  python3 run_execution_feedback.py --consolidate   # JSONs -> docs/*.csv
"""

import os
import sys
import json
import time
import glob
import random
import sqlite3
import datetime

# --------------------------------------------------------------------------
# Configuration (BEFORE importing ai.* so env is visible at import time)
# --------------------------------------------------------------------------
MODEL      = os.getenv("EF_MODEL", "llama3.2")
REPS       = int(os.getenv("EF_REPS", "3"))
DB_TYPE    = os.getenv("EF_DB", "sqlite")
ARMS       = [a.strip() for a in os.getenv(
    "EF_ARMS", "rag,exec_feedback,hybrid,rag_validation").split(",")
    if a.strip()]
SCHEMAS    = [s.strip() for s in os.getenv(
    "EF_SCHEMAS", "basico,biblio,northwind,innova,postulaciones").split(",")
    if s.strip()]
NUM_CTX    = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
TIMEOUT    = int(os.getenv("EF_TIMEOUT", "1200"))
MAX_RETRIES = int(os.getenv("EF_MAX_RETRIES", "5"))
MAX_ATTEMPTS = int(os.getenv("EF_MAX_ATTEMPTS", "3"))
SLEEP_CFG  = float(os.getenv("EF_SLEEP", "0"))

VALID_ARMS = ("rag", "exec_feedback", "hybrid", "rag_validation")
for a in ARMS:
    if a not in VALID_ARMS:
        sys.exit(f"Unknown EF_ARMS entry: {a} (valid: {VALID_ARMS})")

os.environ["OLLAMA_MODEL"] = MODEL

REPORTS_DIR = os.path.join("reports", "execution_feedback")
os.makedirs(REPORTS_DIR, exist_ok=True)


def canon(name: str) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


# --------------------------------------------------------------------------
# Instrumented LLM wrapper (same as run_scale_reference.py / run_context_arms.py)
# --------------------------------------------------------------------------
USAGE_LOG = []


def _is_transient(exc: Exception) -> bool:
    s = str(exc).lower()
    return any(k in s for k in (
        "429", "resourceexhausted", "resource_exhausted", "quota",
        "rate limit", "500", "502", "503", "504",
        "timeout", "timed out", "connection", "unavailable"))


def _retrying_generate(super_generate, tag, *args, **kwargs):
    t0 = time.perf_counter()
    attempts = 0
    while True:
        attempts += 1
        try:
            result = super_generate(*args, **kwargs)
            break
        except Exception as e:
            if attempts <= MAX_RETRIES and _is_transient(e):
                wait = min(20 * attempts + random.uniform(0, 5), 90)
                print(f"  [retry {attempts}/{MAX_RETRIES}] {tag}: {e} "
                      f"-> sleep {wait:.0f}s")
                time.sleep(wait)
                continue
            raise
    elapsed = time.perf_counter() - t0
    msg = result.generations[0].message
    meta = getattr(msg, "response_metadata", {}) or {}
    usage = getattr(msg, "usage_metadata", None) or {}
    USAGE_LOG.append({
        "tag": tag,
        "prompt_tokens": (meta.get("prompt_eval_count")
                          or usage.get("input_tokens")),
        "output_tokens": (meta.get("eval_count")
                          or usage.get("output_tokens")),
        "elapsed_s": round(elapsed, 3),
        "attempts": attempts,
    })
    return result


from langchain_ollama import ChatOllama  # noqa: E402


class InstrumentedChatOllama(ChatOllama):
    def _generate(self, *args, **kwargs):
        return _retrying_generate(super()._generate, "ollama",
                                  *args, **kwargs)


def make_llm():
    return InstrumentedChatOllama(
        model=MODEL,
        temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.2")),
        num_ctx=NUM_CTX,
        num_gpu=int(os.getenv("OLLAMA_NUM_GPU", "99")),
        verbose=False,
        timeout=TIMEOUT,
        keep_alive="10m",
    )


# --------------------------------------------------------------------------
# Harness imports (after env setup), then patch the LLM factory
# --------------------------------------------------------------------------
from ai.main import (  # noqa: E402
    _build_chain, _generate_migrations, _generate_with_correction,
    _validate_structure,
)
from ai.services.migration_generator import (  # noqa: E402
    generate_sql_migrations_with_rag, parse_migration_blocks,
)
from ai.services.ingestion import ingest_puml, split_documents  # noqa: E402
import ai.services.vector_store as _vs  # noqa: E402
import ai.services.retrieval as _ret  # noqa: E402

_ret.create_llm = make_llm


def _score(m):
    """Weighted selection score, identical to ai.main._generate_with_correction."""
    if not m:
        return -1.0
    return (m.get("table_accuracy", 0) * 2.0
            + (m.get("foreign_key_accuracy") or 0) * 3.0
            + m.get("f1", 0)
            + m.get("full_schema_accuracy", 0) * 5.0)


# --------------------------------------------------------------------------
# Sandbox execution on a fresh in-memory SQLite database
# --------------------------------------------------------------------------
def extract_statements(sql_text: str):
    """Up-block SQL statements (DBMate markers and comments stripped)."""
    if not sql_text or str(sql_text).startswith("Error:"):
        return []
    tables = parse_migration_blocks(sql_text)
    stmts = []
    for k in sorted(tables):
        up = tables[k].up or ""
        lines = [ln for ln in up.splitlines()
                 if not ln.strip().startswith("--")]
        for piece in "\n".join(lines).split(";"):
            piece = piece.strip()
            if piece:
                stmts.append(piece)
    return stmts


def try_execute(stmts):
    """Execute statements inside one transaction on a :memory: SQLite DB."""
    if not stmts:
        return False, "no parseable migration blocks"
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")
        for s in stmts:
            conn.execute(s)
        conn.commit()
        return True, ""
    except Exception as e:
        conn.rollback()
        return False, f"{type(e).__name__}: {e}"
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Feedback loops
# --------------------------------------------------------------------------
def run_exec_feedback(chain, schema_path):
    """Execution-only feedback (flores2025-style): retry on engine error."""
    sql = _generate_migrations("rag", chain, DB_TYPE, schema_path)
    first_sql = sql
    attempts = []
    for i in range(MAX_ATTEMPTS):
        ok, err = try_execute(extract_statements(sql))
        attempts.append({"i": i, "exec_ok": ok, "error": err})
        if ok:
            return sql, first_sql, attempts
        if i < MAX_ATTEMPTS - 1:
            msg = ("La ejecución del SQL anterior en una base de datos "
                   "SQLite desechable falló con este error del motor:\n"
                   f"{err}")
            sql = generate_sql_migrations_with_rag(
                chain, DB_TYPE, schema_path, extra_instructions=msg)
            if not sql or str(sql).startswith("Error:"):
                break
    return sql, first_sql, attempts


def run_hybrid(chain, schema_path):
    """Execution + structural feedback; best-by-score selection."""
    sql = _generate_migrations("rag", chain, DB_TYPE, schema_path)
    first_sql = sql
    best = {"sql": sql, "score": -1.0, "i": -1}
    attempts = []
    for i in range(MAX_ATTEMPTS):
        report = metrics = None
        if sql and not str(sql).startswith("Error:"):
            report, metrics = _validate_structure(
                schema_path, sql, DB_TYPE, verbose=False)
        ok, err = try_execute(extract_statements(sql))
        s = _score(metrics)
        if s > best["score"]:
            best = {"sql": sql, "score": s, "i": i}
        attempts.append({"i": i, "exec_ok": ok, "error": err,
                         "is_valid": bool(report and report.is_valid),
                         "score": round(s, 4)})
        if ok and report is not None and report.is_valid:
            return sql, first_sql, attempts
        if i < MAX_ATTEMPTS - 1:
            parts = []
            if report is not None and not report.is_valid:
                parts.append("ERRORES ESTRUCTURALES (validador):\n"
                             + report.summary())
            if not ok:
                parts.append("ERROR DE EJECUCIÓN en SQLite desechable:\n"
                             + err)
            msg = "\n\n".join(parts) if parts else \
                "Revisa y corrige el SQL completo."
            sql = generate_sql_migrations_with_rag(
                chain, DB_TYPE, schema_path, extra_instructions=msg)
            if not sql or str(sql).startswith("Error:"):
                break
    return best["sql"], first_sql, attempts


# --------------------------------------------------------------------------
# Schema discovery / vector store
# --------------------------------------------------------------------------
def find_schema_path(name: str) -> str:
    env = os.getenv(f"EF_PUML_{name.upper()}")
    if env:
        p = os.path.abspath(env)
        if os.path.exists(p):
            return p
        sys.exit(f"EF_PUML_{name.upper()}={env} does not exist")
    cand = os.path.join("schemas", f"{name}.puml")
    if os.path.exists(cand):
        return os.path.abspath(cand)
    matches = [p for p in glob.glob(f"**/{name}.puml", recursive=True)
               if "chroma" not in p and "node_modules" not in p]
    if not matches:
        sys.exit(f"PUML for schema '{name}' not found. "
                 f"Set EF_PUML_{name.upper()}=/abs/path/{name}.puml")
    return os.path.abspath(matches[0])


def build_vdb(schema_path: str, schema_name: str):
    _vs.PERSIST_DIRECTORY = os.path.join("chroma_db_ef", schema_name)
    content = ingest_puml(schema_path)
    if not content:
        sys.exit(f"Could not ingest {schema_path}")
    chunks = split_documents(content, schema_path)
    vdb = _vs.create_vector_db(chunks, schema_path)
    if vdb._collection.count() <= 0:
        sys.exit(f"Vector DB for {schema_name} is empty; aborting.")
    return vdb


# --------------------------------------------------------------------------
# One configuration
# --------------------------------------------------------------------------
def out_path(schema, arm, rep):
    return os.path.join(
        REPORTS_DIR,
        f"{canon('ollama_' + MODEL)}__{schema}__{DB_TYPE}__{arm}__r{rep}.json")


def run_config(schema, schema_path, arm, rep, vdb):
    USAGE_LOG.clear()
    chain = _build_chain("rag", vdb, schema_path)

    first_sql = final_sql = None
    attempts = []
    iters = 0
    if arm == "rag":
        final_sql = _generate_migrations("rag", chain, DB_TYPE, schema_path)
        first_sql = final_sql
    elif arm == "rag_validation":
        final_sql, iters, _, _ = _generate_with_correction(
            chain, DB_TYPE, schema_path)
    elif arm == "exec_feedback":
        final_sql, first_sql, attempts = run_exec_feedback(chain, schema_path)
    elif arm == "hybrid":
        final_sql, first_sql, attempts = run_hybrid(chain, schema_path)

    def _valid(sql):
        return (sql is not None
                and not str(sql).startswith("Error:")
                and "No puedo cumplir" not in str(sql))

    metrics_first = metrics_final = None
    if _valid(first_sql):
        _, metrics_first = _validate_structure(
            schema_path, first_sql, DB_TYPE, verbose=False)
    if _valid(final_sql):
        _, metrics_final = _validate_structure(
            schema_path, final_sql, DB_TYPE, verbose=False)
    exec_ok, exec_err = try_execute(extract_statements(final_sql))

    calls = list(USAGE_LOG)
    if not _valid(final_sql):
        status = "api_error"
    elif metrics_final is None:
        status = "parse_failure"
    else:
        status = "ok"
    n_attempts = (len(attempts) if attempts
                  else (iters + 1 if arm == "rag_validation" else 1))

    return {
        "provider": "ollama", "model": MODEL, "schema": schema,
        "db": DB_TYPE, "arm": arm, "rep": rep, "status": status,
        "exec_ok": exec_ok, "exec_error": exec_err,
        "attempts": n_attempts, "attempts_detail": attempts,
        "iters": iters, "n_gens": len(calls), "num_ctx": NUM_CTX,
        "metrics_first": metrics_first, "metrics": metrics_final,
        "prompt_tokens": sum(c["prompt_tokens"] or 0 for c in calls),
        "output_tokens": sum(c["output_tokens"] or 0 for c in calls),
        "max_prompt_tokens": max([c["prompt_tokens"] or 0 for c in calls],
                                 default=0),
        "elapsed_s": round(sum(c["elapsed_s"] for c in calls), 3),
        "calls": calls,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    }


# --------------------------------------------------------------------------
# Main grid
# --------------------------------------------------------------------------
def main():
    total = len(SCHEMAS) * len(ARMS) * REPS
    done = skipped = failed = 0
    print(f"Execution-feedback experiment | model={MODEL} | "
          f"{len(SCHEMAS)} schemas x {len(ARMS)} arms x {REPS} reps "
          f"= {total} configs | db={DB_TYPE} num_ctx={NUM_CTX} "
          f"max_attempts={MAX_ATTEMPTS}")

    for schema in SCHEMAS:
        schema_path = find_schema_path(schema)
        vdb = build_vdb(schema_path, schema)

        for arm in ARMS:
            for rep in range(1, REPS + 1):
                op = out_path(schema, arm, rep)
                if os.path.exists(op):
                    skipped += 1
                    continue
                print(f"[run ] {schema} | {arm} | rep {rep}/{REPS}")
                t0 = time.perf_counter()
                try:
                    rec = run_config(schema, schema_path, arm, rep, vdb)
                except Exception as e:
                    failed += 1
                    print(f"  [FAIL] {schema}/{arm}/r{rep}: {e} "
                          f"(no JSON written; rerun to retry)")
                    continue
                if rec["status"] == "api_error" or rec["n_gens"] == 0:
                    failed += 1
                    print(f"  [API-ERROR] {schema}/{arm}/r{rep}: no LLM call "
                          f"succeeded; no JSON written (rerun to retry)")
                    continue
                with open(op, "w", encoding="utf-8") as f:
                    json.dump(rec, f, indent=2, ensure_ascii=False)
                done += 1
                m = rec["metrics"] or {}
                mf = rec["metrics_first"] or {}
                print(f"  [ok:{rec['status']}] gens={rec['n_gens']} "
                      f"attempts={rec['attempts']} exec={rec['exec_ok']} "
                      f"TA={mf.get('table_accuracy')}->{m.get('table_accuracy')} "
                      f"FK={mf.get('foreign_key_accuracy')}->{m.get('foreign_key_accuracy')} "
                      f"Full={m.get('full_schema_accuracy')} "
                      f"({time.perf_counter()-t0:.0f}s)")
                if SLEEP_CFG > 0:
                    time.sleep(SLEEP_CFG)

    print(f"\nDone: {done} new, {skipped} resumed, {failed} failed "
          f"(target {total}).")
    if failed:
        print("Re-run the script to retry failed configs (resume is "
              "automatic).")


# --------------------------------------------------------------------------
# Consolidation
# --------------------------------------------------------------------------
def consolidate():
    rows = []
    for p in sorted(glob.glob(os.path.join(REPORTS_DIR, "*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                rows.append(json.load(f))
        except Exception as e:
            print(f"[warn] skipping unreadable {p}: {e}")
    rows = [r for r in rows if r.get("model") == MODEL]
    if not rows:
        sys.exit(f"No JSONs for model={MODEL} in {REPORTS_DIR}.")

    def cell(m, key):
        v = (m or {}).get(key, "")
        return "" if v is None else v

    out = os.path.join("docs", f"execution_feedback_{canon(MODEL)}.csv")
    os.makedirs("docs", exist_ok=True)
    cols = ["model", "schema", "db", "arm", "rep", "status", "exec_ok",
            "attempts", "n_gens", "ta_first", "fk_first", "full_first",
            "ta", "fk", "f1", "precision", "recall", "full",
            "prompt_tokens", "output_tokens", "elapsed_s", "num_ctx"]
    with open(out, "w", encoding="utf-8") as f:
        f.write(",".join(cols) + "\n")
        for r in sorted(rows, key=lambda x: (x["schema"], x["arm"],
                                             x["rep"])):
            m, mf = r.get("metrics"), r.get("metrics_first")
            vals = [r["model"], r["schema"], r["db"], r["arm"], r["rep"],
                    r["status"], r["exec_ok"], r["attempts"], r["n_gens"],
                    cell(mf, "table_accuracy"),
                    cell(mf, "foreign_key_accuracy"),
                    cell(mf, "full_schema_accuracy"),
                    cell(m, "table_accuracy"),
                    cell(m, "foreign_key_accuracy"),
                    cell(m, "f1"), cell(m, "precision"), cell(m, "recall"),
                    cell(m, "full_schema_accuracy"),
                    r["prompt_tokens"], r["output_tokens"],
                    r["elapsed_s"], r["num_ctx"]]
            f.write(",".join(str(v) for v in vals) + "\n")
    print(f"[csv] {out}  ({len(rows)} rows)")

    def mean(xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) / len(xs) if xs else float("nan")

    print(f"  per-arm summary ({MODEL}, status=ok):")
    for arm in ARMS:
        ok = [r for r in rows if r["arm"] == arm and r["status"] == "ok"]
        if not ok:
            print(f"    {arm:15s}: no ok runs")
            continue
        g = lambda key, first=False: mean(
            (r["metrics_first"] if first else r["metrics"] or {}).get(key)
            if (r["metrics_first"] if first else r["metrics"]) else None
            for r in ok)
        ex = mean(1.0 if r["exec_ok"] else 0.0 for r in ok)
        at = mean(float(r["attempts"]) for r in ok)
        print(f"    {arm:15s}: n={len(ok)} exec_ok={ex:.2f} "
              f"attempts~{at:.1f} | "
              f"TA {g('table_accuracy', True):.3f}->{g('table_accuracy'):.3f} "
              f"FK {g('foreign_key_accuracy', True):.3f}->{g('foreign_key_accuracy'):.3f} "
              f"Full {g('full_schema_accuracy', True):.3f}->{g('full_schema_accuracy'):.3f}")


if __name__ == "__main__":
    if "--consolidate" in sys.argv:
        consolidate()
    else:
        main()