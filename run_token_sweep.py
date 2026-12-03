#!/usr/bin/env python3
"""
run_token_sweep.py — Reviewer 4 / C8: prompt-token profiling WITHOUT
full generation.

For each model (one process per model, selected via OLLAMA_MODEL), each
schema and each prompt type, this script builds the EXACT prompt the
pipeline would send (same chains, same templates, same retriever) and
generates a single token (num_predict=1), so Ollama reports the exact
prompt token count (prompt_eval_count) at a fraction of the cost.

Prompt types (column "mode"):
  llm_only           direct prompt, "(sin contexto RAG)" placeholder
  rag                RAG prompt with retrieved context (K=5)
  rag_feedback_worst RAG prompt + worst-case correction feedback (the
                     validation report of a dummy one-table SQL, i.e.
                     nearly all expected tables/columns/FKs missing)

The counts are compared against NUM_CTX (default 4096, the value used in
all experiments) to test the reviewer's hypothesis that degradation on
the large schemas may stem from prompt length / context truncation.

Output (appended, resumable): docs/token_sweep.csv
  llm,schema,db,mode,prompt_tokens,num_ctx,exceeds_ctx

Optional: --outputs-dir DIR scans migrations_dict_*.json files saved by
previous benchmark runs, reconstructs the generated SQL and counts its
tokens with the current model's tokenizer (chat-template overhead of a
few tokens included; documented as an approximation).

Usage:
  OLLAMA_MODEL=llama3.2 python3 run_token_sweep.py
  OLLAMA_MODEL=llama3.2 python3 run_token_sweep.py --outputs-dir tmp
"""

import os
import sys
import csv
import glob
import json
import time

MODEL   = os.environ["OLLAMA_MODEL"]  # required; one model per process
DB_TYPE = os.getenv("SWEEP_DB", "postgres")
SCHEMAS = [s.strip() for s in os.getenv(
    "SWEEP_SCHEMAS", "basico,biblio,northwind,innova,postulaciones").split(",")
    if s.strip()]
NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
MODES   = ["llm_only", "rag", "rag_feedback_worst"]
OUT_CSV = os.path.join("docs", "token_sweep.csv")
OUT_TOK = os.path.join("docs", "output_token_lengths.csv")

from langchain_ollama import ChatOllama  # noqa: E402

USAGE_LOG = []


class ProbeChatOllama(ChatOllama):
    """ChatOllama that records prompt_eval_count/eval_count per call."""

    def _generate(self, *args, **kwargs):
        t0 = time.perf_counter()
        result = super()._generate(*args, **kwargs)
        msg = result.generations[0].message
        meta = getattr(msg, "response_metadata", {}) or {}
        usage = getattr(msg, "usage_metadata", None) or {}
        USAGE_LOG.append({
            "prompt_tokens": (meta.get("prompt_eval_count")
                              or usage.get("input_tokens")),
            "output_tokens": (meta.get("eval_count")
                              or usage.get("output_tokens")),
            "elapsed_s": round(time.perf_counter() - t0, 3),
        })
        return result


def probe_factory():
    return ProbeChatOllama(
        model=MODEL,
        temperature=0.2,
        num_ctx=NUM_CTX,
        num_gpu=int(os.getenv("OLLAMA_NUM_GPU", "99")),
        num_predict=1,          # <-- we only need the prompt side
        verbose=False,
        timeout=int(os.getenv("SWEEP_TIMEOUT", "300")),
        keep_alive="10m",
    )


from ai.main import _build_chain, _generate_migrations, _validate_structure  # noqa: E402
from ai.services.migration_generator import generate_sql_migrations_with_rag  # noqa: E402
from ai.services.ingestion import ingest_puml, split_documents  # noqa: E402
import ai.services.vector_store as _vs  # noqa: E402
import ai.services.retrieval as _ret  # noqa: E402

_ret.create_llm = probe_factory


def find_schema_path(name: str) -> str:
    env = os.getenv(f"SWEEP_PUML_{name.upper()}")
    if env:
        return os.path.abspath(env)
    matches = [p for p in glob.glob(f"**/{name}.puml", recursive=True)
               if "chroma" not in p and "node_modules" not in p]
    matches += [p for p in glob.glob(f"**/{name}/modelo.puml", recursive=True)
                if "chroma" not in p]
    if not matches:
        sys.exit(f"PUML for schema '{name}' not found. "
                 f"Set SWEEP_PUML_{name.upper()}=/abs/path/{name}.puml")
    return os.path.abspath(matches[0])


def build_vdb(schema_path: str, schema_name: str):
    _vs.PERSIST_DIRECTORY = os.path.join("chroma_db_tokens", schema_name)
    content = ingest_puml(schema_path)
    chunks = split_documents(content, schema_path)
    vdb = _vs.create_vector_db(chunks, schema_path)
    if vdb._collection.count() <= 0:
        sys.exit(f"Vector DB for {schema_name} is empty; aborting.")
    return vdb


def existing_rows():
    done = set()
    if os.path.exists(OUT_CSV):
        with open(OUT_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                done.add((row["llm"], row["schema"], row["mode"]))
    return done


def append_row(row):
    os.makedirs("docs", exist_ok=True)
    new = not os.path.exists(OUT_CSV)
    with open(OUT_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["llm", "schema", "db", "mode", "prompt_tokens",
                        "num_ctx", "exceeds_ctx"])
        w.writerow(row)


def worst_case_feedback(puml_path: str) -> str:
    """Validation report of a dummy one-table SQL: nearly everything missing."""
    dummy = "CREATE TABLE __sweep_dummy__ (id INT PRIMARY KEY);"
    report, _ = _validate_structure(puml_path, dummy, DB_TYPE, verbose=False)
    if report is None:
        return ""
    return report.summary()


def sweep():
    done = existing_rows()
    print(f"Token sweep | model={MODEL} | {len(SCHEMAS)} schemas x "
          f"{len(MODES)} prompt types | num_ctx={NUM_CTX}")
    for schema in SCHEMAS:
        puml = find_schema_path(schema)
        vdb = build_vdb(puml, schema)
        for mode in MODES:
            if (MODEL, schema, mode) in done:
                print(f"[skip] {MODEL} | {schema} | {mode}")
                continue
            USAGE_LOG.clear()
            out = None
            if mode == "llm_only":
                chain = _build_chain("llm_only", None, puml)
                out = _generate_migrations("llm_only", chain, DB_TYPE, puml)
            elif mode == "rag":
                chain = _build_chain("rag", vdb, puml)
                out = _generate_migrations("rag", chain, DB_TYPE, puml)
            else:  # rag_feedback_worst
                chain = _build_chain("rag", vdb, puml)
                feedback = worst_case_feedback(puml)
                out = generate_sql_migrations_with_rag(
                    chain, DB_TYPE, puml, extra_instructions=feedback)
            if not USAGE_LOG:
                # generation failed before reaching the LLM (or error was
                # swallowed by the harness); do NOT write a zero row
                print(f"[error] {MODEL} | {schema} | {mode}: no LLM call "
                      f"recorded; output was: {str(out)[:200]}")
                continue
            ptoks = max([c["prompt_tokens"] or 0 for c in USAGE_LOG],
                        default=0)
            exceeds = 1 if ptoks > NUM_CTX else 0
            append_row([MODEL, schema, DB_TYPE, mode, ptoks, NUM_CTX,
                        exceeds])
            flag = "  <-- EXCEEDS num_ctx" if exceeds else ""
            print(f"[ok] {MODEL} | {schema} | {mode}: "
                  f"prompt_tokens={ptoks}{flag}")
    print(f"\nRows appended to {OUT_CSV}")


def outputs_tokens(dir_path: str):
    """Token count of previously generated SQL (migrations_dict_*.json)."""
    files = sorted(glob.glob(os.path.join(dir_path, "migrations_dict_*.json")))
    if not files:
        sys.exit(f"No migrations_dict_*.json in {dir_path}")
    llm = probe_factory()
    os.makedirs("docs", exist_ok=True)
    with open(OUT_TOK, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "llm_tokenizer", "sql_tokens"])
        for p in files:
            with open(p, encoding="utf-8") as fh:
                d = json.load(fh)
            sql = "\n\n".join(t.get("up", "") for t in d.values())
            USAGE_LOG.clear()
            llm.invoke(sql)
            toks = USAGE_LOG[0]["prompt_tokens"] if USAGE_LOG else None
            w.writerow([os.path.basename(p), MODEL, toks])
            print(f"[ok] {os.path.basename(p)}: {toks} tokens")
    print(f"\nWritten: {OUT_TOK}  (approximation: includes chat-template "
          f"overhead of a few tokens)")


if __name__ == "__main__":
    if "--outputs-dir" in sys.argv:
        i = sys.argv.index("--outputs-dir")
        outputs_tokens(sys.argv[i + 1])
    else:
        sweep()