"""Run the 10 evaluation questions against a retriever and save results to eval/results_*.json.

Usage:
    uv run python -m src.run_eval basic
    uv run python -m src.run_eval graph
    uv run python -m src.run_eval template   # Day 4
    uv run python -m src.run_eval all        # runs everything available

Auto-scores using a simple heuristic:
  hit = at least one expected_entity appears among top-k retrieved _key's.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = ROOT / "eval" / "questions.json"
RESULTS_DIR = ROOT / "eval"


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS_PATH.read_text())["questions"]


def hit_at_k(top_k, expected_entities: list[str]) -> bool:
    if not expected_entities:
        return True
    retrieved_keys = {h.doc.get("_key") for h in top_k}
    return any(e in retrieved_keys for e in expected_entities)


def _build_retriever(name: str):
    if name == "basic":
        from src.retriever_basic import BasicRetriever
        return BasicRetriever()
    if name == "graph":
        from src.retriever_graph import GraphEnhancedRetriever
        return GraphEnhancedRetriever(seed_k=3, hops=2)
    if name == "template":
        from src.retriever_template import AQLTemplateRetriever
        return AQLTemplateRetriever()
    raise ValueError(f"Unknown retriever '{name}'.")


def run(retriever_name: str, k: int = 5) -> dict:
    retriever = _build_retriever(retriever_name)
    questions = load_questions()
    print(f"\n=== {retriever_name.upper()} | k={k} | {len(questions)} questions ===\n")

    per_question = []
    for q in questions:
        t0 = time.perf_counter()
        hits = retriever.search_all(q["question"], k=k)
        latency_ms = (time.perf_counter() - t0) * 1000

        is_hit = hit_at_k(hits, q.get("expected_entities", []))
        per_question.append({
            "id": q["id"],
            "category": q["category"],
            "question": q["question"],
            "expected_entities": q.get("expected_entities", []),
            "hit": is_hit,
            "latency_ms": round(latency_ms, 1),
            "top_k": [h.to_dict() for h in hits],
        })
        flag = "OK " if is_hit else "MISS"
        print(f"  [{flag}] {q['id']:>4}  ({latency_ms:>5.0f} ms)  {q['question']}")

    summary = {
        "n_questions": len(questions),
        "n_hits": sum(1 for r in per_question if r["hit"]),
        "hit_rate": round(sum(1 for r in per_question if r["hit"]) / len(questions), 3),
        "latency_p50_ms": round(statistics.median(r["latency_ms"] for r in per_question), 1),
        "latency_max_ms": round(max(r["latency_ms"] for r in per_question), 1),
    }
    result = {"retriever": retriever_name, "k": k, "summary": summary, "per_question": per_question}

    print("\n--- Summary ---")
    for key, val in summary.items():
        print(f"  {key}: {val}")

    out_path = RESULTS_DIR / f"results_{retriever_name}.json"
    out_path.write_text(json.dumps(result, indent=2))
    print(f"\nWrote {out_path.relative_to(ROOT)}")
    return result


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("retriever", choices=["basic", "graph", "template", "all"])
    p.add_argument("--k", type=int, default=5)
    args = p.parse_args()

    if args.retriever == "all":
        for name in ("basic", "graph", "template"):
            try:
                run(name, args.k)
            except Exception as e:
                print(f"\n  skipping {name}: {e}")
    else:
        run(args.retriever, args.k)


if __name__ == "__main__":
    main()
