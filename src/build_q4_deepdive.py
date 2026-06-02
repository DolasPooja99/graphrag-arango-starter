"""Generate the Q4 deep-dive doc.

The question 'What other movies feature actors who appeared in The Matrix?'
is the single best illustration of why no one retriever wins everything.

Run as:    uv run python -m src.build_q4_deepdive
Writes:    blog/Q4_DEEP_DIVE.md
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "eval"
SRC_DIR = ROOT / "src"
OUT = ROOT / "blog" / "Q4_DEEP_DIVE.md"


def load(name: str) -> dict:
    return json.loads((EVAL_DIR / f"results_{name}.json").read_text())


def q4_top(result: dict) -> dict:
    return next(q for q in result["per_question"] if q["id"] == "q4")


def main() -> None:
    basic = q4_top(load("basic"))
    graph = q4_top(load("graph"))
    tpl = q4_top(load("template"))

    out: list[str] = []
    out.append("# Q4 Deep Dive — The One Question That Broke Two of Three Retrievers\n")
    out.append("## The question\n")
    out.append(f"> *{basic['question']}*\n")
    out.append("**Expected answer:** `john_wick` — Keanu Reeves was in both The Matrix and John Wick.\n")
    out.append("This is a **2-hop graph question with anchor exclusion**:\n")
    out.append("> The Matrix → its actors → their **other** movies → ✅ John Wick\n")

    out.append("## Why this question is special\n")
    out.append("Three things make Q4 brutal for naive retrievers:\n")
    out.append("1. **No vocabulary overlap** — John Wick's description (\"ex-hitman, gangsters\") shares ZERO words with The Matrix")
    out.append("2. **Multi-hop** — the answer is 2 graph edges away (movie → actor → movie)")
    out.append("3. **Anchor exclusion** — you must *exclude* The Matrix itself from results, even though it shares all actors with itself\n")

    out.append("## How each retriever fared\n")
    out.append("### 1. Basic Vector Retriever — MISS\n")
    out.append("```")
    for i, h in enumerate(basic["top_k"], 1):
        out.append(f"  #{i}  score={h['score']:.4f}  {h['title_or_name']}  [{h['collection']}]")
    out.append("```")
    out.append(f"  latency: **{basic['latency_ms']} ms**  →  ❌ MISS\n")
    out.append("**Why it failed:** Vector found *Matrix actors* (Carrie-Anne, Keanu, Guy Pearce) — which is semantically related — "
               "but it has no notion of 'the question is asking about movies', and certainly no way to walk from Keanu to John Wick.\n")

    out.append("### 2. Graph-Enhanced Retriever — MISS\n")
    out.append("```")
    for i, h in enumerate(graph["top_k"], 1):
        via = f"  via {h['via']}" if h.get("via") else ""
        out.append(f"  #{i}  score={h['score']:.4f}  hop={h['hop']}  {h['title_or_name']}{via}")
    out.append("```")
    out.append(f"  latency: **{graph['latency_ms']} ms**  →  ❌ MISS\n")
    out.append("**Why it failed:** the graph *did* walk to John Wick from Keanu, but the multi-seed accumulation "
               "(Matrix is reached from Carrie-Anne + Keanu + Laurence + …) gave The Matrix and Matrix Reloaded *enormous* scores. "
               "John Wick (reached from only Keanu) ended up at rank 6+ — outside top-5.\n")

    out.append("### 3. AQL Template Retriever — HIT ✅\n")
    out.append("```")
    for i, h in enumerate(tpl["top_k"], 1):
        out.append(f"  #{i}  score={h['score']:.4f}  {h['title_or_name']}  ({h.get('template')})")
    out.append("```")
    out.append(f"  latency: **{tpl['latency_ms']} ms**  →  ✅ HIT  ({tpl['latency_ms']:.1f} ms)\n")
    out.append("**Why it won:** the `other_films_sharing_cast` template encodes the *exact intent* "
               "— including the anchor exclusion (`FILTER other._key != m._key`). "
               "Regex picks up \"other movies\", entity matching extracts `matrix`, the AQL runs deterministically.\n")

    out.append("## The Template That Cracked It\n")
    tpl_src = (SRC_DIR / "retriever_template.py").read_text()
    m = re.search(r'name="other_films_sharing_cast".*?aql="""(.*?)"""', tpl_src, re.S)
    if m:
        out.append("```aql")
        out.append(m.group(1).strip())
        out.append("```")
    out.append("")
    out.append("Two critical lines:\n")
    out.append("- `FOR other IN 1..1 OUTBOUND actor acted_in` — walks the second hop")
    out.append("- `FILTER other._key != m._key` — excludes the anchor (The Matrix itself)\n")
    out.append("And `COLLECT key = other._key WITH COUNT INTO shared / SORT shared DESC` ranks results by *how many actors* they share with the anchor — Matrix Reloaded (3 shared) > John Wick (1 shared). That ordering is the cherry on top.\n")

    out.append("## The Lesson\n")
    out.append("> **Q4 is unwinnable without encoding the intent.** Vector cannot \"reason\". Graph traversal can walk but cannot *exclude*. "
               "The only way to nail it cheaply is to write a template for the pattern — and then the answer is sub-millisecond, deterministic, and explainable.\n")

    out.append("Pure vector RAG is the wrong default for this class of question. Production GraphRAG needs a router.")

    OUT.write_text("\n".join(out))
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
