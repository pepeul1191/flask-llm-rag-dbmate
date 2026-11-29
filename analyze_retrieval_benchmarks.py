#!/usr/bin/env python3
"""
Analiza los benchmarks de retrieval para reportar:
- |R_q| por query (media, mediana, min, max, distribución)
- cuántas queries tienen el relationship chunk como relevante
"""
import json
import os
import glob
import statistics
from collections import defaultdict, Counter

BENCH_DIR = "benchmarks"  # ajusta si es otra ruta
SCHEMAS = ["basico", "biblio", "northwind", "innova", "postulaciones"]

# Si conoces el chunk_id del relationship chunk por schema, ponlo aquí.
# Si no, se infiere como el chunk con chunk_type="relationships" en el vector store.
# Por ahora asumimos que el relationship chunk es el último chunk_id del schema.

for schema in SCHEMAS:
    path = os.path.join(BENCH_DIR, f"{schema}_retrieval.json")
    if not os.path.exists(path):
        print(f"⚠️  No existe {path}")
        continue

    with open(path, encoding="utf-8") as fh:
        bench = json.load(fh)

    queries = bench.get("queries", [])
    if not queries:
        print(f"⚠️  {schema}: sin queries")
        continue

    sizes = [len(q.get("relevant_chunks", [])) for q in queries]
    n = len(sizes)

    print(f"\n=== {schema} ({n} queries) ===")
    print(f"  |R_q| media   : {statistics.mean(sizes):.2f}")
    print(f"  |R_q| mediana : {statistics.median(sizes):.1f}")
    print(f"  |R_q| min/max : {min(sizes)} / {max(sizes)}")
    print(f"  Distribución  : {dict(Counter(sizes))}")

    # Cuántas queries tienen el relationship chunk como relevante
    # (asumiendo que el relationship chunk tiene un chunk_id conocido)
    # Si no lo conoces, imprime los chunk_ids más frecuentes en relevant_chunks
    all_relevant = Counter()
    for q in queries:
        for cid in q.get("relevant_chunks", []):
            all_relevant[cid] += 1
    print(f"  Top-5 chunk_ids más frecuentes en relevant_chunks:")
    for cid, count in all_relevant.most_common(5):
        print(f"    chunk_id={cid}: {count}/{n} queries ({100*count/n:.1f}%)")