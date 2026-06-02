"""Compare results across all 3 retrievers and produce a markdown report for the blog.

Run as:    uv run python -m src.compare
Writes:    eval/comparison.md
"""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "eval"
NAMES = ["basic", "graph", "template"]


def _load(name: str) -> dict | None:
    p = EVAL_DIR / f"results_{name}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())


def _index_by_qid(result: dict) -> dict:
    return {q["id"]: q for q in result["per_question"]}


def main() -> None:
    results = {n: _load(n) for n in NAMES}
    available = [n for n, r in results.items() if r is not None]
    if not available:
        print("No results files found — run the eval first.")
        return

    by_qid = {n: _index_by_qid(results[n]) for n in available}
    questions = results[available[0]]["per_question"]

    out: list[str] = []
    out.append("# Retriever Comparison\n")
    out.append("3 retrievers x 10 questions x 5 hits each. Auto-scored hit@5.\n")

    # Summary table
    out.append("## Summary\n")
    out.append("| Retriever | Hit rate | p50 latency | Max latency |")
    out.append("|---|---|---|---|")
    for n in available:
        s = results[n]["summary"]
        out.append(
            f"| **{n}** | {s['n_hits']}/{s['n_questions']} "
            f"({int(s['hit_rate']*100)}%) | {s['latency_p50_ms']} ms | {s['latency_max_ms']} ms |"
        )
    out.append("")

    # Per-question hit table
    out.append("## Per-question hit map\n")
    header = "| qid | category | question | " + " | ".join(available) + " |"
    sep = "|---|---|---|" + "---|" * len(available)
    out.append(header)
    out.append(sep)
    for q in questions:
        qid = q["id"]
        row = [qid, q["category"], q["question"][:60]]
        for n in available:
            r = by_qid[n].get(qid)
            row.append("✅" if (r and r["hit"]) else "❌")
        out.append("| " + " | ".join(row) + " |")
    out.append("")

    # Per-question top-1 detail
    out.append("## Per-question top-1 hit by retriever\n")
    for q in questions:
        out.append(f"### {q['id']} — {q['question']}")
        out.append(f"_expected: `{q.get('expected_entities', [])}`_  \n")
        for n in available:
            r = by_qid[n].get(qid := q["id"])
            top = r["top_k"][0] if r and r["top_k"] else None
            if top is None:
                out.append(f"- **{n}**: _(no result)_")
            else:
                title = top.get("title_or_name") or top.get("key") or "?"
                out.append(f"- **{n}**: `{title}` (score {top['score']}, {r['latency_ms']} ms, hit={r['hit']})")
        out.append("")

    # Winners section
    out.append("## Which retriever wins which question\n")
    out.append("| qid | category | winner | notes |")
    out.append("|---|---|---|---|")
    for q in questions:
        qid = q["id"]
        hits = {n: by_qid[n][qid]["hit"] for n in available if qid in by_qid[n]}
        winners = [n for n, h in hits.items() if h]
        if not winners:
            winner = "(none)"
            note = "all retrievers missed"
        elif len(winners) == len(available):
            winner = "all"
            note = "all three retrieved a relevant doc"
        else:
            winner = ", ".join(winners)
            note = ""
        out.append(f"| {qid} | {q['category']} | {winner} | {note} |")

    md = "\n".join(out)
    out_path = EVAL_DIR / "comparison.md"
    out_path.write_text(md)
    print(f"Wrote {out_path.relative_to(ROOT)}\n")
    print(md)


if __name__ == "__main__":
    main()
