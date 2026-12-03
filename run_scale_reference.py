#!/usr/bin/env python3
"""
run_scale_reference.py — Reviewer 4 / Comment 8: scale-reference arm.

Runs ONE reference model (a 7-8B quantized local model and/or a hosted
model) over the postgres column of the main grid:

    3 modes (llm_only, rag, rag_validation) x 5 schemas x REPS repetitions

reusing the EXACT harness functions (ai.main._build_chain,
_generate_migrations, _generate_with_correction, _validate_structure), so
prompts, fallback, correction loop, scoring weights and validation are
identical to the main experiment. The only difference is the LLM behind
the chain, injected by monkeypatching ai.services.retrieval.create_llm.

Instrumentation added (not present in the original harness):
  - per-LLM-call token usage (Ollama: prompt_eval_count / eval_count;
    Gemini: usage_metadata.input_tokens / output_tokens)
  - per-call wall-clock time
  - per-config generation count (budget consumed by the correction loop)

Output:
  - one JSON per config in reports/scale_reference/  (resumable: existing
    JSONs are skipped; JSONs are NOT written when every generation of the
    config failed at API level, so infra failures are retried on rerun)
  - --consolidate merges all JSONs into docs/scale_reference_<model>.csv

Configuration (env vars):
  SCALE_PROVIDER   ollama | gemini          (default: ollama)
  SCALE_MODEL      Ollama tag               (default: qwen2.5:7b)
  GEMINI_MODEL     hosted model name        (default: gemini-2.5-flash)
  GOOGLE_API_KEY   required if provider=gemini
  SCALE_REPS       repetitions per config   (default: 3)
  SCALE_DB         backend                  (default: postgres)
  SCALE_MODES      comma list               (default: llm_only,rag,rag_validation)
  SCALE_SCHEMAS    comma list of schema names (default: the five schemas)
  SCALE_PUML_<NAME>  explicit path to <name>.puml (overrides auto-discovery)
  SCALE_SLEEP      seconds between configs  (default: 0 ollama / 8 gemini)
  SCALE_TIMEOUT    per-call timeout, s      (default: 1200)
  SCALE_MAX_RETRIES  retries on 429/5xx     (default: 5)
  OLLAMA_NUM_CTX   context window           (default: 4096, as in the paper)
  AI_MAX_CORRECTION_ITERS  MUST stay 3 (paper value); the script warns if not.

Usage:
  python3 run_scale_reference.py                 # run grid (resumable)
  python3 run_scale_reference.py --consolidate   # JSONs -> docs/*.csv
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
PROVIDER   = os.getenv("SCALE_PROVIDER", "ollama").strip().lower()
MODEL      = os.getenv("SCALE_MODEL", "qwen2.5:7b")
GEMINI_MOD = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
REPS       = int(os.getenv("SCALE_REPS", "3"))
DB_TYPE    = os.getenv("SCALE_DB", "postgres")
MODES      = [m.strip() for m in os.getenv(
    "SCALE_MODES", "llm_only,rag,rag_validation").split(",") if m.strip()]
SCHEMAS    = [s.strip() for s in os.getenv(
    "SCALE_SCHEMAS", "basico,biblio,northwind,innova,postulaciones").split(",")
    if s.strip()]
NUM_CTX    = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
TIMEOUT    = int(os.getenv("SCALE_TIMEOUT", "1200"))
MAX_RETRIES = int(os.getenv("SCALE_MAX_RETRIES", "5"))
SLEEP_CFG  = float(os.getenv("SCALE_SLEEP",
                             "8" if PROVIDER == "gemini" else "0"))

# The harness reads OLLAMA_MODEL at import time; keep it consistent.
if PROVIDER == "ollama":
    os.environ["OLLAMA_MODEL"] = MODEL

if os.getenv("AI_MAX_CORRECTION_ITERS", "3") != "3":
    print("WARNING: AI_MAX_CORRECTION_ITERS != 3; the correction-loop budget "
          "would differ from the main experiment. Unset it.", file=sys.stderr)

REPORTS_DIR = os.path.join("reports", "scale_reference")
os.makedirs(REPORTS_DIR, exist_ok=True)


def canon(name: str) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


# --------------------------------------------------------------------------
# Instrumented LLM wrappers (capture token usage per call + retry/backoff)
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


def make_llm_factory():
    """Returns a zero-arg factory replacing ai.services.retrieval.create_llm."""
    if PROVIDER == "ollama":
        from langchain_ollama import ChatOllama

        class InstrumentedChatOllama(ChatOllama):
            def _generate(self, *args, **kwargs):
                return _retrying_generate(super()._generate, "ollama",
                                          *args, **kwargs)

        def factory():
            return InstrumentedChatOllama(
                model=MODEL,
                temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.2")),
                num_ctx=NUM_CTX,
                num_gpu=int(os.getenv("OLLAMA_NUM_GPU", "99")),
                verbose=False,
                timeout=TIMEOUT,
                keep_alive="10m",
            )
        return factory

    if PROVIDER == "gemini":
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            sys.exit("GOOGLE_API_KEY is required for SCALE_PROVIDER=gemini "
                     "(create a free key at https://aistudio.google.com/apikey)")
        try:
            import requests
        except ImportError:
            sys.exit("pip install requests  is required for "
                     "SCALE_PROVIDER=gemini")
        from langchain_core.language_models.chat_models import BaseChatModel
        from langchain_core.messages import AIMessage
        from langchain_core.outputs import ChatGeneration, ChatResult

        class GeminiRESTChat(BaseChatModel):
            """Dependency-free Gemini chat model (v1beta generateContent).

            Deliberately avoids langchain-google-genai: installing it
            upgrades langchain-core and breaks the pinned experiment
            environment (requirements.txt). Only `requests` is needed.
            """
            model: str
            api_key: str
            temperature: float = 0.2
            timeout: int = 1200
            max_output_tokens: int = 8192

            @property
            def _llm_type(self) -> str:
                return "gemini-rest"

            def _generate(self, messages, stop=None, run_manager=None,
                          **kwargs):
                contents = []
                for m in messages:
                    role = "model" if getattr(m, "type", "") == "ai" \
                        else "user"
                    text = m.content if isinstance(m.content, str) \
                        else str(m.content)
                    contents.append({"role": role,
                                     "parts": [{"text": text}]})
                gen_cfg = {"temperature": self.temperature,
                           "maxOutputTokens": self.max_output_tokens}
                if stop:
                    gen_cfg["stopSequences"] = list(stop)
                url = ("https://generativelanguage.googleapis.com/v1beta/"
                       f"models/{self.model}:generateContent")
                resp = requests.post(
                    url, params={"key": self.api_key},
                    json={"contents": contents, "generationConfig": gen_cfg},
                    timeout=self.timeout)
                if resp.status_code != 200:
                    raise RuntimeError(
                        f"Gemini HTTP {resp.status_code}: {resp.text[:300]}")
                data = resp.json()
                cands = data.get("candidates") or []
                if not cands:
                    raise RuntimeError("Gemini returned no candidates: "
                                       f"{str(data)[:300]}")
                parts = (cands[0].get("content") or {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts)
                um = data.get("usageMetadata") or {}
                msg = AIMessage(
                    content=text,
                    usage_metadata={
                        "input_tokens": um.get("promptTokenCount"),
                        "output_tokens": um.get("candidatesTokenCount"),
                        "total_tokens": um.get("totalTokenCount"),
                    })
                return ChatResult(generations=[ChatGeneration(message=msg)])

        class InstrumentedChatGemini(GeminiRESTChat):
            def _generate(self, *args, **kwargs):
                return _retrying_generate(super()._generate, "gemini",
                                          *args, **kwargs)

        def factory():
            return InstrumentedChatGemini(
                model=GEMINI_MOD,
                api_key=api_key,
                temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.2")),
                timeout=TIMEOUT,
            )
        return factory

    sys.exit(f"Unknown SCALE_PROVIDER: {PROVIDER}")


# --------------------------------------------------------------------------
# Harness imports (after env setup), then patch the LLM factory
# --------------------------------------------------------------------------
from ai.main import (  # noqa: E402
    _build_chain, _generate_migrations, _generate_with_correction,
    _validate_structure,
)
from ai.services.ingestion import ingest_puml, split_documents  # noqa: E402
import ai.services.vector_store as _vs  # noqa: E402
import ai.services.retrieval as _ret  # noqa: E402

_ret.create_llm = make_llm_factory()


# --------------------------------------------------------------------------
# Schema discovery
# --------------------------------------------------------------------------
def find_schema_path(name: str) -> str:
    env = os.getenv(f"SCALE_PUML_{name.upper()}")
    if env:
        p = os.path.abspath(env)
        if os.path.exists(p):
            return p
        sys.exit(f"SCALE_PUML_{name.upper()}={env} does not exist")
    matches = [p for p in glob.glob(f"**/{name}.puml", recursive=True)
               if "chroma" not in p and "node_modules" not in p]
    matches += [p for p in glob.glob(f"**/{name}/modelo.puml", recursive=True)
                if "chroma" not in p]
    if not matches:
        sys.exit(f"PUML for schema '{name}' not found. "
                 f"Set SCALE_PUML_{name.upper()}=/abs/path/{name}.puml")
    return os.path.abspath(matches[0])


def build_vdb(schema_path: str, schema_name: str):
    """Fresh Chroma dir per schema (avoids the cross-schema readonly issue)."""
    _vs.PERSIST_DIRECTORY = os.path.join("chroma_db_scale", schema_name)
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
# One configuration
# --------------------------------------------------------------------------
def out_path(schema, mode, rep):
    base = f"{canon(PROVIDER + '_' + (MODEL if PROVIDER == 'ollama' else GEMINI_MOD))}"
    return os.path.join(
        REPORTS_DIR,
        f"{base}__{schema}__{DB_TYPE}__{mode}__r{rep}.json")


def run_config(schema, schema_path, mode, rep, vdb):
    USAGE_LOG.clear()
    chain = _build_chain(mode, vdb, schema_path)

    iters = 0
    report = metrics = None
    if mode == "rag_validation":
        sql, iters, report, metrics = _generate_with_correction(
            chain, DB_TYPE, schema_path)
        selected_iter = iters
    else:
        sql = _generate_migrations(mode, chain, DB_TYPE, schema_path)
        selected_iter = 0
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
    rec = {
        "provider": PROVIDER,
        "model": MODEL if PROVIDER == "ollama" else GEMINI_MOD,
        "schema": schema,
        "db": DB_TYPE,
        "mode": mode,
        "rep": rep,
        "status": status,
        "n_gens": len(calls),
        "iters": iters,
        "selected_iter": selected_iter,
        "num_ctx": NUM_CTX,
        "metrics": metrics,
        "prompt_tokens": sum(c["prompt_tokens"] or 0 for c in calls),
        "output_tokens": sum(c["output_tokens"] or 0 for c in calls),
        "max_prompt_tokens": max([c["prompt_tokens"] or 0 for c in calls],
                                 default=0),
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
    total = len(SCHEMAS) * len(MODES) * REPS
    done = skipped = failed = 0
    print(f"Scale-reference arm | provider={PROVIDER} "
          f"model={MODEL if PROVIDER == 'ollama' else GEMINI_MOD} "
          f"| {len(SCHEMAS)} schemas x {len(MODES)} modes x {REPS} reps "
          f"= {total} configs | db={DB_TYPE} num_ctx={NUM_CTX}")

    for schema in SCHEMAS:
        schema_path = find_schema_path(schema)
        need_vdb = any(m in ("rag", "rag_validation") for m in MODES)
        vdb = build_vdb(schema_path, schema) if need_vdb else None

        for mode in MODES:
            for rep in range(1, REPS + 1):
                op = out_path(schema, mode, rep)
                if os.path.exists(op):
                    skipped += 1
                    continue
                print(f"[run ] {schema} | {mode} | rep {rep}/{REPS}")
                t0 = time.perf_counter()
                try:
                    rec = run_config(schema, schema_path, mode, rep, vdb)
                except Exception as e:
                    failed += 1
                    print(f"  [FAIL] {schema}/{mode}/r{rep}: {e} "
                          f"(no JSON written; rerun to retry)")
                    continue
                if rec["status"] == "api_error":
                    failed += 1
                    print(f"  [API-ERROR] {schema}/{mode}/r{rep}: "
                          f"all generations failed; no JSON written "
                          f"(rerun to retry)")
                    continue
                with open(op, "w", encoding="utf-8") as f:
                    json.dump(rec, f, indent=2, ensure_ascii=False)
                done += 1
                m = rec["metrics"] or {}
                print(f"  [ok:{rec['status']}] gens={rec['n_gens']} "
                      f"iters={rec['iters']} "
                      f"TA={m.get('table_accuracy')} "
                      f"FK={m.get('foreign_key_accuracy')} "
                      f"Full={m.get('full_schema_accuracy')} "
                      f"tok(p/o)={rec['prompt_tokens']}/{rec['output_tokens']} "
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
    if not rows:
        sys.exit(f"No JSONs in {REPORTS_DIR}; nothing to consolidate.")

    groups = {}
    for r in rows:
        groups.setdefault((r["provider"], r["model"]), []).append(r)

    for (provider, model), rs in sorted(groups.items()):
        out = os.path.join("docs",
                           f"scale_reference_{canon(provider + '_' + model)}.csv")
        os.makedirs("docs", exist_ok=True)
        cols = ["provider", "llm", "schema", "db", "mode", "rep", "status",
                "n_gens", "iters", "selected_iter", "ta", "fk", "f1",
                "precision", "recall", "full", "prompt_tokens",
                "output_tokens", "max_prompt_tokens", "max_output_tokens",
                "elapsed_s", "num_ctx"]
        with open(out, "w", encoding="utf-8") as f:
            f.write(",".join(cols) + "\n")
            for r in sorted(rs, key=lambda x: (x["schema"], x["mode"],
                                               x["rep"])):
                m = r.get("metrics") or {}
                vals = [provider, model, r["schema"], r["db"], r["mode"],
                        r["rep"], r["status"], r["n_gens"], r["iters"],
                        r["selected_iter"],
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
        print(f"[csv] {out}  ({len(rs)} rows)")

        # quick per-mode summary over successful runs
        print(f"  per-mode means ({model}, status=ok):")
        for mode in MODES:
            ok = [r for r in rs
                  if r["mode"] == mode and r["status"] == "ok"]
            if not ok:
                print(f"    {mode:15s}: no ok runs")
                continue
            ta = sum(r["metrics"]["table_accuracy"] for r in ok) / len(ok)
            fk_vals = [r["metrics"].get("foreign_key_accuracy")
                       for r in ok]
            fk_vals = [v for v in fk_vals if v is not None]
            fk = sum(fk_vals) / len(fk_vals) if fk_vals else float("nan")
            full = sum(r["metrics"]["full_schema_accuracy"]
                       for r in ok) / len(ok)
            ptok = sum(r["prompt_tokens"] for r in ok) / len(ok)
            otok = sum(r["output_tokens"] for r in ok) / len(ok)
            print(f"    {mode:15s}: n={len(ok)} TA={ta:.3f} FK={fk:.3f} "
                  f"Full={full:.3f} prompt_tok~{ptok:.0f} "
                  f"output_tok~{otok:.0f}")


if __name__ == "__main__":
    if "--consolidate" in sys.argv:
        consolidate()
    else:
        main()