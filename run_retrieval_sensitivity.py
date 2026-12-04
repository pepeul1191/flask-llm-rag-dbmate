#!/usr/bin/env python3
"""
run_retrieval_sensitivity.py — Reviewer 4 / Comment 3: retrieval-layer
sensitivity analysis (NO LLM calls; embeddings only, takes minutes).

For each schema it:
  1. Rebuilds the exact chunk set with ai.services.ingestion.split_documents
     (so chunk_ids match the benchmark relevance judgments).
  2. Loads the benchmark queries from benchmarks/<schema>_retrieval.json
     (format: {"queries": [{"query": ..., "relevant_chunks": [ids]}]}).
  3. Computes the paper's retrieval metrics (ai.evaluation.retrieval_metrics
     .compute_retrieval_metrics) at K in SENS_KS (default 1,3,5,10) with the
     ORIGINAL relevance judgments.
  4. Recomputes the same metrics with a STRICTER relevance rule: a relevant
     chunk is kept only if it covers an entity explicitly named in the query
     text (word-boundary match). Queries naming no known entity keep their
     original judgment and are counted as 'unattributed'.
  5. Reports how many queries have AP = 0 at each K (this decides whether
     MAP and MAP+ can differ at all) and sanity-checks the K=5/original
     numbers against Table 7 of the manuscript.

Output:
  - docs/retrieval_sensitivity.csv          one row per schema x rule x K
  - reports/retrieval_sensitivity/<schema>_<rule>_k<K>.json  per-query detail
  - stdout: corpus stats, query samples, Table-7 reproduction check

Configuration (env vars):
  SENS_SCHEMAS     comma list   (default: basico,biblio,northwind,innova,postulaciones)
  SENS_KS          comma list   (default: 1,3,5,10)
  SENS_BENCH_DIR   benchmark dir (default: benchmarks)
  SENS_PUML_DIR    schema dir   (default: schemas  — the CANONICAL folder)
  SENS_PUML_<NAME> explicit path override for schema <name>

Usage:
  python3 run_retrieval_sensitivity.py
"""

import os
import re
import sys
import json
import glob
import datetime

SCHEMAS = [s.strip() for s in os.getenv(
    "SENS_SCHEMAS", "basico,biblio,northwind,innova,postulaciones").split(",")
    if s.strip()]
KS = sorted({int(k) for k in os.getenv("SENS_KS", "1,3,5,10").split(",")})
BENCH_DIR = os.getenv("SENS_BENCH_DIR", "benchmarks")
PUML_DIR = os.getenv("SENS_PUML_DIR", "schemas")

# Table 7 of the manuscript (K=5, original relevance): MAP, P@5, R@5, NDCG@5
TABLE7 = {
    "basico":        (0.813, 0.320, 1.000, 0.892),
    "biblio":        (0.823, 0.295, 1.000, 0.887),
    "northwind":     (0.872, 0.287, 1.000, 0.922),
    "innova":        (0.994, 0.269, 1.000, 0.997),
    "postulaciones": (0.727, 0.257, 0.867, 0.798),
}

REPORTS_DIR = os.path.join("reports", "retrieval_sensitivity")
os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs("docs", exist_ok=True)

from ai.services.ingestion import ingest_puml, split_documents  # noqa: E402
from ai.services.retrieval import create_retriever  # noqa: E402
import ai.services.vector_store as _vs  # noqa: E402
from ai.evaluation.retrieval_metrics import compute_retrieval_metrics  # noqa: E402


def find_schema_path(name: str) -> str:
    env = os.getenv(f"SENS_PUML_{name.upper()}")
    if env:
        p = os.path.abspath(env)
        if os.path.exists(p):
            return p
        sys.exit(f"SENS_PUML_{name.upper()}={env} does not exist")
    cand = os.path.join(PUML_DIR, f"{name}.puml")
    if os.path.exists(cand):
        return os.path.abspath(cand)
    matches = [p for p in glob.glob(f"**/{name}.puml", recursive=True)
               if "chroma" not in p and "node_modules" not in p]
    if not matches:
        sys.exit(f"PUML for schema '{name}' not found. "
                 f"Set SENS_PUML_{name.upper()}=/abs/path/{name}.puml")
    return os.path.abspath(matches[0])


def build_vdb(schema_path: str, schema_name: str):
    """Fresh Chroma dir per schema (avoids the cross-schema readonly issue)."""
    _vs.PERSIST_DIRECTORY = os.path.join("chroma_db_sens", schema_name)
    content = ingest_puml(schema_path)
    if not content:
        sys.exit(f"Could not ingest {schema_path}")
    chunks = split_documents(content, schema_path)
    vdb = _vs.create_vector_db(chunks, schema_path)
    n = vdb._collection.count()
    if n <= 0:
        sys.exit(f"Vector DB for {schema_name} is empty; aborting.")
    return vdb, chunks, content


def extract_entities(content: str):
    return re.findall(
        r'entity\s+"?([A-Za-z_]\w*)"?\s*(?:as\s+\w+)?\s*\{',
        content, re.IGNORECASE)


def word_match(name: str, text: str) -> bool:
    return re.search(r'\b' + re.escape(name) + r'\b', text, re.IGNORECASE) \
        is not None


def strict_relevance(queries, chunk_by_id, entities):
    """Keep a relevant chunk only if it covers an entity named in the query."""
    strict_queries, n_unattr, n_dropped = [], 0, 0
    for q in queries:
        mentioned = [e for e in entities if word_match(e, q["query"])]
        rel = list(q.get("relevant_chunks", []))
        if not mentioned:
            n_unattr += 1
            strict_queries.append({"query": q["query"], "relevant_chunks": rel})
            continue
        kept = []
        for cid in rel:
            chunk = chunk_by_id.get(cid)
            if chunk is None:
                continue
            if any(word_match(e, chunk.page_content) for e in mentioned):
                kept.append(cid)
        n_dropped += len(rel) - len(kept)
        strict_queries.append({"query": q["query"], "relevant_chunks": kept})
    return strict_queries, n_unattr, n_dropped


def summarize(metrics, queries):
    aps = [pq["AP"] for pq in metrics["per_query"]]
    rel_sizes = [len(q.get("relevant_chunks", [])) for q in queries]
    return {
        "MAP": metrics["MAP"], "MAP+": metrics["MAP+"],
        "MRR": metrics["MRR"], "Top1": metrics["Top1"],
        "P@K": metrics["Precision@K"], "R@K": metrics["Recall@K"],
        "NDCG@K": metrics["NDCG@K"],
        "P@5": metrics["P@5"], "R@5": metrics["R@5"],
        "NDCG@5": metrics["NDCG@5"],
        "n_queries": metrics["n_queries"],
        "n_zero_ap": sum(1 for a in aps if a == 0.0),
        "min_ap": round(min(aps), 4) if aps else None,
        "mean_rel": round(sum(rel_sizes) / len(rel_sizes), 4)
        if rel_sizes else None,
        "max_rel": max(rel_sizes) if rel_sizes else None,
    }


def main():
    rows = []
    print(f"Retrieval sensitivity | schemas={SCHEMAS} | Ks={KS} | "
          f"bench_dir={BENCH_DIR} | puml_dir={PUML_DIR}")

    for schema in SCHEMAS:
        schema_path = find_schema_path(schema)
        bench_path = os.path.join(BENCH_DIR, f"{schema}_retrieval.json")
        if not os.path.exists(bench_path):
            print(f"\n[skip] {schema}: benchmark not found: {bench_path}")
            continue
        with open(bench_path, encoding="utf-8") as f:
            bench = json.load(f)
        queries = bench["queries"]

        vdb, chunks, content = build_vdb(schema_path, schema)
        entities = extract_entities(content)
        chunk_by_id = {c.metadata.get("chunk_id"): c for c in chunks}
        strict_queries, n_unattr, n_dropped = strict_relevance(
            queries, chunk_by_id, entities)

        print(f"\n=== {schema} ===")
        print(f"  corpus: {len(chunks)} chunks "
              f"({sum(1 for c in chunks if c.metadata.get('chunk_type') == 'entity')} entity, "
              f"{sum(1 for c in chunks if c.metadata.get('chunk_type') == 'relationships')} relationships), "
              f"{len(entities)} entities")
        print(f"  queries: {len(queries)} | strict rule: "
              f"{n_dropped} relevant-chunk attributions dropped, "
              f"{n_unattr} queries without entity mention (kept as-is)")
        print("  sample queries (original -> strict relevant):")
        for q, sq in list(zip(queries, strict_queries))[:3]:
            print(f"    Q: {q['query'][:110]!r}")
            print(f"       rel={q.get('relevant_chunks')} -> {sq['relevant_chunks']}")
            for cid in q.get("relevant_chunks", []):
                ch = chunk_by_id.get(cid)
                if ch is not None:
                    preview = " ".join(ch.page_content.split())[:80]
                    print(f"       chunk {cid} [{ch.metadata.get('chunk_type')}]: {preview!r}")

        for rule, qs in (("original", queries), ("strict", strict_queries)):
            for k in KS:
                retriever = create_retriever(vdb, source_file=schema_path, k=k)
                metrics = compute_retrieval_metrics(qs, retriever, k=k)
                s = summarize(metrics, qs)
                row = {"schema": schema, "rule": rule, "K": k,
                       "n_chunks": len(chunks), "n_entities": len(entities),
                       "n_unattributed": n_unattr if rule == "strict" else "",
                       **s}
                rows.append(row)
                print(f"  [{rule:8s}] K={k:2d}: MAP={s['MAP']:.3f} "
                      f"MAP+={s['MAP+']:.3f} P@K={s['P@K']:.3f} "
                      f"R@K={s['R@K']:.3f} NDCG@K={s['NDCG@K']:.3f} "
                      f"MRR={s['MRR']:.3f} zeroAP={s['n_zero_ap']}")
                detail = {"schema": schema, "rule": rule, "K": k,
                          "puml": schema_path, "benchmark": bench_path,
                          "summary": s,
                          "timestamp": datetime.datetime.now().isoformat(
                              timespec="seconds"),
                          "per_query": metrics["per_query"]}
                with open(os.path.join(
                        REPORTS_DIR, f"{schema}_{rule}_k{k}.json"), "w",
                        encoding="utf-8") as f:
                    json.dump(detail, f, indent=2, ensure_ascii=False)

        # Sanity check against Table 7 (K=5, original relevance)
        if schema in TABLE7 and 5 in KS:
            got = next(r for r in rows
                       if r["schema"] == schema and r["rule"] == "original"
                       and r["K"] == 5)
            exp = TABLE7[schema]
            ok = (abs(got["MAP"] - exp[0]) <= 0.01
                  and abs(got["P@5"] - exp[1]) <= 0.01
                  and abs(got["R@5"] - exp[2]) <= 0.01
                  and abs(got["NDCG@5"] - exp[3]) <= 0.01)
            print(f"  [check] Table 7 reproduction (K=5, original): "
                  f"{'OK' if ok else 'MISMATCH'} "
                  f"(expected MAP/P@5/R@5/NDCG@5={exp}, "
                  f"got {got['MAP']}/{got['P@5']}/{got['R@5']}/{got['NDCG@5']})")
            if not ok:
                print("          -> verify that the .puml and the benchmark "
                      "file are the ones used in the paper (schemas/ folder).")

    if not rows:
        sys.exit("No rows produced; check benchmark files and schema paths.")

    cols = ["schema", "rule", "K", "n_queries", "n_chunks", "n_entities",
            "n_unattributed", "MAP", "MAP+", "MRR", "Top1", "P@K", "R@K",
            "NDCG@K", "P@5", "R@5", "NDCG@5", "n_zero_ap", "min_ap",
            "mean_rel", "max_rel"]
    out = os.path.join("docs", "retrieval_sensitivity.csv")
    with open(out, "w", encoding="utf-8") as f:
        f.write(",".join(cols) + "\n")
        for r in rows:
            f.write(",".join(str(r.get(c, "")) for c in cols) + "\n")
    print(f"\n[csv] {out}  ({len(rows)} rows)")
    print(f"[json] per-query detail in {REPORTS_DIR}/")


if __name__ == "__main__":
    main()