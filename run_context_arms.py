#!/usr/bin/env python3
"""
run_context_arms.py — Reviewer 4 / Comment 3: context-provisioning arms.

Same-session controlled experiment over the postgres column:

    FC_ARMS (default: llm_only,rag,llm_full,rag_k3,rag_k10)
      llm_only  : no retrieval (paper baseline)
      rag       : retrieval with K=5 (paper condition in Tables 7-8)
      llm_full  : the WHOLE PUML model placed in the prompt as context
                  (same CHAIN_PROMPT; the retriever is replaced by a
                  constant returning the full file text)
      rag_k3    : retrieval with K=3   } end-to-end K-sensitivity
      rag_k10   : retrieval with K=10  }

    x 5 schemas x FC_REPS repetitions (default 3)

All arms reuse the EXACT harness functions (ai.main._build_chain,
_generate_migrations, _validate_structure; ai.services.retrieval
.create_chain/create_retriever), so prompts, fallback and validation are
identical to the main experiment; only the context provisioning varies.
Instrumentation is identical to run_scale_reference.py (per-call token
usage via an instrumented ChatOllama subclass, retry/backoff).

Output:
  - one JSON per config in reports/context_arms/  (resumable: existing
    JSONs are skipped; nothing is written when no LLM call succeeded)
  - --consolidate merges all JSONs into docs/context_arms_<model>.csv

Configuration (env vars):
  FC_MODEL       Ollama tag  (default: llama3.2 — the main-grid model)
  FC_REPS        repetitions (default: 3)
  FC_DB          backend     (default: postgres)
  FC_ARMS        comma list  (default: llm_only,rag,llm_full,rag_k3,rag_k10)
  FC_SCHEMAS     comma list  (default: the five schemas)
  FC_PUML_<NAME> explicit path override (default folder: schemas/)
  FC_SLEEP       seconds between configs (default: 0)
  FC_TIMEOUT     per-call timeout, s (default: 1200)
  OLLAMA_NUM_CTX context window (default: 4096, as in the paper)
  OLLAMA_NUM_GPU GPU layers   (default: 99; llama3.2 fits fully in 4 GB VRAM)

Usage:
  python3 run_context_arms.py                 # run grid (resumable)
  python3 run_context_arms.py --consolidate   # JSONs -> docs/*.csv
"""

import os
import sys
import json
import time
import glob
import random
import datetime

# --------------------------------------------------------------------------
# Configuration (BEFORE importing ai.* so env is visible at import time)
# --------------------------------------------------------------------------
MODEL      = os.getenv("FC_MODEL", "llama3.2")
REPS       = int(os.getenv("FC_REPS", "3"))
DB_TYPE    = os.getenv("FC_DB", "postgres")
ARMS       = [a.strip() for a in os.getenv(
    "FC_ARMS", "llm_only,rag,llm_full,rag_k3,rag_k10").split(",") if a.strip()]
SCHEMAS    = [s.strip() for s in os.getenv(
    "FC_SCHEMAS", "basico,biblio,northwind,innova,postulaciones").split(",")
    if s.strip()]
NUM_CTX    = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
TIMEOUT    = int(os.getenv("FC_TIMEOUT", "1200"))
MAX_RETRIES = int(os.getenv("FC_MAX_RETRIES", "5"))
SLEEP_CFG  = float(os.getenv("FC_SLEEP", "0"))

VALID_ARMS = ("llm_only", "rag", "llm_full", "rag_k3", "rag_k10")
for a in ARMS:
    if a not in VALID_ARMS:
        sys.exit(f"Unknown FC_ARMS entry: {a} (valid: {VALID_ARMS})")

# The harness reads OLLAMA_MODEL at import time; keep it consistent.
os.environ["OLLAMA_MODEL"] = MODEL

REPORTS_DIR = os.path.join("reports", "context_arms")
os.makedirs(REPORTS_DIR, exist_ok=True)


def canon(name: str) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


# --------------------------------------------------------------------------
# Instrumented LLM wrapper (same as run_scale_reference.py)
# --------------------------------------------------------------------------
USAGE_LOG = []  # one dict per LLM call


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
    prompt_tokens = (meta.get("prompt_eval_count")
                     or usage.get("input_tokens"))
    output_tokens = (meta.get("eval_count")
                     or usage.get("output_tokens"))
    USAGE_LOG.append({
        "tag": tag,
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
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
from langchain_core.output_parsers import StrOutputParser  # noqa: E402
from langchain_core.runnables import RunnablePassthrough  # noqa: E402

from ai.main import _build_chain, _generate_migrations, _validate_structure  # noqa: E402
from ai.prompts.templates import CHAIN_PROMPT  # noqa: E402
from ai.services.ingestion import ingest_puml, split_documents  # noqa: E402
import ai.services.vector_store as _vs  # noqa: E402
import ai.services.retrieval as _ret  # noqa: E402

_ret.create_llm = make_llm


# --------------------------------------------------------------------------
# Schema discovery / vector store
# --------------------------------------------------------------------------
def find_schema_path(name: str) -> str:
    env = os.getenv(f"FC_PUML_{name.upper()}")
    if env:
        p = os.path.abspath(env)
        if os.path.exists(p):
            return p
        sys.exit(f"FC_PUML_{name.upper()}={env} does not exist")
    cand = os.path.join("schemas", f"{name}.puml")
    if os.path.exists(cand):
        return os.path.abspath(cand)
    matches = [p for p in glob.glob(f"**/{name}.puml", recursive=True)
               if "chroma" not in p and "node_modules" not in p]
    if not matches:
        sys.exit(f"PUML for schema '{name}' not found. "
                 f"Set FC_PUML_{name.upper()}=/abs/path/{name}.puml")
    return os.path.abspath(matches[0])


def build_vdb(schema_path: str, schema_name: str):
    """Fresh Chroma dir per schema (avoids the cross-schema readonly issue)."""
    _vs.PERSIST_DIRECTORY = os.path.join("chroma_db_arms", schema_name)
    content = ingest_puml(schema_path)
    if not content:
        sys.exit(f"Could not ingest {schema_path}")
    chunks = split_documents(content, schema_path)
    vdb = _vs.create_vector_db(chunks, schema_path)
    n = vdb._collection.count()
    if n <= 0:
        sys.exit(f"Vector DB for {schema_name} is empty; aborting.")
    print(f"[vdb] {schema_name}: {len(chunks)} chunks, {n} indexed "
          f"({_vs.PERSIST_DIRECTORY})")
    return vdb


# --------------------------------------------------------------------------
# Chain builders per arm
# --------------------------------------------------------------------------
def build_chain_for_arm(arm: str, vdb, schema_path: str):
    if arm == "llm_only":
        return _build_chain("llm_only", None, schema_path)
    if arm == "rag":
        return _build_chain("rag", vdb, schema_path)  # paper K=5
    if arm.startswith("rag_k"):
        k = int(arm.split("_k")[1])
        retriever = _ret.create_retriever(vdb, source_file=schema_path, k=k)
        return _ret.create_chain(retriever)
    if arm == "llm_full":
        with open(schema_path, encoding="utf-8") as f:
            full_text = f.read()
        llm = _ret.create_llm()
        return (
            {"context": lambda _: full_text,
             "question": RunnablePassthrough()}
            | CHAIN_PROMPT | llm | StrOutputParser()
        )
    sys.exit(f"no chain builder for arm {arm}")


# --------------------------------------------------------------------------
# One configuration
# --------------------------------------------------------------------------
def out_path(schema, arm, rep):
    return os.path.join(
        REPORTS_DIR,
        f"{canon('ollama_' + MODEL)}__{schema}__{DB_TYPE}__{arm}__r{rep}.json")


def run_config(schema, schema_path, arm, rep, vdb):
    USAGE_LOG.clear()
    chain = build_chain_for_arm(arm, vdb, schema_path)

    # All arms generate through the same harness entry points: llm_only via
    # generate_sql_migrations_direct; the context arms via
    # generate_sql_migrations_with_rag (the chain supplies the context).
    gen_mode = "llm_only" if arm == "llm_only" else "rag"
    sql = _generate_migrations(gen_mode, chain, DB_TYPE, schema_path)

    report = metrics = None
    if sql and not str(sql).startswith("Error:"):
        report, metrics = _validate_structure(
            schema_path, sql, DB_TYPE, verbose=False)

    if sql is None or str(sql).startswith("Error:"):
        status = "api_error"
    elif metrics is None:
        status = "parse_failure"
    else:
        status = "ok"

    calls = list(USAGE_LOG)
    max_ptok = max([c["prompt_tokens"] or 0 for c in calls], default=0)
    rec = {
        "provider": "ollama",
        "model": MODEL,
        "schema": schema,
        "db": DB_TYPE,
        "arm": arm,
        "rep": rep,
        "status": status,
        "n_gens": len(calls),
        "num_ctx": NUM_CTX,
        "ctx_overflow": max_ptok >= NUM_CTX,
        "metrics": metrics,
        "prompt_tokens": sum(c["prompt_tokens"] or 0 for c in calls),
        "output_tokens": sum(c["output_tokens"] or 0 for c in calls),
        "max_prompt_tokens": max_ptok,
        "max_output_tokens": max([c["output_tokens"] or 0 for c in calls],
                                 default=0),
        "elapsed_s": round(sum(c["elapsed_s"] for c in calls), 3),
        "calls": calls,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    return rec


# --------------------------------------------------------------------------
# Main grid
# --------------------------------------------------------------------------
def main():
    total = len(SCHEMAS) * len(ARMS) * REPS
    done = skipped = failed = 0
    print(f"Context-arms experiment | model={MODEL} | {len(SCHEMAS)} schemas "
          f"x {len(ARMS)} arms x {REPS} reps = {total} configs | "
          f"db={DB_TYPE} num_ctx={NUM_CTX} arms={ARMS}")

    for schema in SCHEMAS:
        schema_path = find_schema_path(schema)
        need_vdb = any(a.startswith("rag") for a in ARMS)
        vdb = build_vdb(schema_path, schema) if need_vdb else None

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
                flag = " CTX_OVERFLOW!" if rec["ctx_overflow"] else ""
                print(f"  [ok:{rec['status']}] gens={rec['n_gens']} "
                      f"TA={m.get('table_accuracy')} "
                      f"FK={m.get('foreign_key_accuracy')} "
                      f"Full={m.get('full_schema_accuracy')} "
                      f"tok(p/o)={rec['prompt_tokens']}/{rec['output_tokens']} "
                      f"max_ptok={rec['max_prompt_tokens']}"
                      f"{flag} ({time.perf_counter()-t0:.0f}s)")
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
        sys.exit(f"No JSONs for model={MODEL} in {REPORTS_DIR}; "
                 f"nothing to consolidate.")

    out = os.path.join("docs", f"context_arms_{canon(MODEL)}.csv")
    os.makedirs("docs", exist_ok=True)
    cols = ["model", "schema", "db", "arm", "rep", "status", "n_gens",
            "ctx_overflow", "ta", "fk", "f1", "precision", "recall", "full",
            "prompt_tokens", "output_tokens", "max_prompt_tokens",
            "max_output_tokens", "elapsed_s", "num_ctx"]
    with open(out, "w", encoding="utf-8") as f:
        f.write(",".join(cols) + "\n")
        for r in sorted(rows, key=lambda x: (x["schema"], x["arm"],
                                             x["rep"])):
            m = r.get("metrics") or {}
            vals = [r["model"], r["schema"], r["db"], r["arm"], r["rep"],
                    r["status"], r["n_gens"], r.get("ctx_overflow", ""),
                    m.get("table_accuracy", ""),
                    m.get("foreign_key_accuracy", ""),
                    m.get("f1", ""),
                    m.get("precision", ""),
                    m.get("recall", ""),
                    m.get("full_schema_accuracy", ""),
                    r["prompt_tokens"], r["output_tokens"],
                    r["max_prompt_tokens"], r["max_output_tokens"],
                    r["elapsed_s"], r["num_ctx"]]
            f.write(",".join(str(v) for v in vals) + "\n")
    print(f"[csv] {out}  ({len(rows)} rows)")

    over = [r for r in rows if r.get("ctx_overflow")]
    if over:
        print(f"WARNING: {len(over)} configs hit the num_ctx limit "
              f"({NUM_CTX}); their prompts were truncated by Ollama:")
        for r in over:
            print(f"  {r['schema']}/{r['arm']}/r{r['rep']} "
                  f"max_ptok={r['max_prompt_tokens']}")

    print(f"  per-arm means ({MODEL}, status=ok):")
    for arm in ARMS:
        ok = [r for r in rows if r["arm"] == arm and r["status"] == "ok"]
        if not ok:
            print(f"    {arm:10s}: no ok runs")
            continue
        ta = sum(r["metrics"]["table_accuracy"] for r in ok) / len(ok)
        fk_vals = [r["metrics"].get("foreign_key_accuracy") for r in ok]
        fk_vals = [v for v in fk_vals if v is not None]
        fk = sum(fk_vals) / len(fk_vals) if fk_vals else float("nan")
        full = sum(r["metrics"]["full_schema_accuracy"] for r in ok) / len(ok)
        ptok = sum(r["prompt_tokens"] for r in ok) / len(ok)
        print(f"    {arm:10s}: n={len(ok)} TA={ta:.3f} FK={fk:.3f} "
              f"Full={full:.3f} prompt_tok~{ptok:.0f}")

    # per-schema TA/FK/Full by arm (for the per-schema discussion)
    print("  per-schema x arm (status=ok):")
    for schema in SCHEMAS:
        parts = []
        for arm in ARMS:
            ok = [r for r in rows if r["schema"] == schema
                  and r["arm"] == arm and r["status"] == "ok"]
            if not ok:
                continue
            ta = sum(r["metrics"]["table_accuracy"] for r in ok) / len(ok)
            parts.append(f"{arm}={ta:.3f}")
        if parts:
            print(f"    {schema:15s}: " + "  ".join(parts))


if __name__ == "__main__":
    if "--consolidate" in sys.argv:
        consolidate()
    else:
        main()