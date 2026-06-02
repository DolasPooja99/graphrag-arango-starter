"""Generate a blog-ready Code+Output comparison doc.

Reads all 3 retriever sources + their eval JSONs and writes
blog/CODE_AND_OUTPUT_COMPARISON.md with side-by-side code blocks,
per-question output tables, and a "winners" summary.

Run as:    uv run python -m src.build_comparison_doc
"""
from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "eval"
SRC_DIR = ROOT / "src"
BLOG_DIR = ROOT / "blog"
BLOG_DIR.mkdir(exist_ok=True)


def loc(path: Path) -> int:
    return sum(1 for line in path.read_text().splitlines() if line.strip())


def extract_block(path: Path, start_marker: str, end_marker: str = '"""') -> str:
    txt = path.read_text()
    start = txt.find(start_marker)
    if start == -1:
        return f"(could not find marker '{start_marker}' in {path.name})"
    rest = txt[start + len(start_marker):]
    end = rest.find(end_marker)
    return rest[:end].strip() if end != -1 else rest.strip()


def load_results(name: str) -> dict | None:
    p = EVAL_DIR / f"results_{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def by_qid(result: dict) -> dict:
    return {q["id"]: q for q in result["per_question"]}


out: list[str] = []

out.append("# Code + Output Comparison: 3 GraphRAG Retrievers on ArangoDB\n")
out.append("Side-by-side: how each retriever is built, and how each answers the same questions.\n")

basic_loc = loc(SRC_DIR / "retriever_basic.py")
graph_loc = loc(SRC_DIR / "retriever_graph.py")
tpl_loc = loc(SRC_DIR / "retriever_template.py")

r_basic = load_results("basic")
r_graph = load_results("graph")
r_tpl = load_results("template")

out.append("## At a glance\n")
out.append("| Retriever | Strategy | Lines | Hit rate | p50 latency |")
out.append("|---|---|---|---|---|")
for name, strat, n_loc, res in [
    ("Basic Vector", "pure cosine similarity", basic_loc, r_basic),
    ("Graph-Enhanced", "vector seeds + multi-hop traversal", graph_loc, r_graph),
    ("AQL Templates", "keyword intent + parameterized AQL", tpl_loc, r_tpl),
]:
    if res:
        s = res["summary"]
        out.append(
            f"| **{name}** | {strat} | {n_loc} | {s['n_hits']}/{s['n_questions']} "
            f"({int(s['hit_rate']*100)}%) | {s['latency_p50_ms']} ms |"
        )
    else:
        out.append(f"| **{name}** | {strat} | {n_loc} | _no results yet_ | — |")
out.append("")

out.append("## Core AQL side-by-side\n")
out.append("All three retrievers ultimately execute AQL — but they encode very different intents.\n")

out.append("### 1. Basic Vector Retriever — one query, no graph\n")
out.append("```aql")
out.append(extract_block(SRC_DIR / "retriever_basic.py", 'SEARCH_AQL = """'))
out.append("```")
out.append("- **Strengths**: simplest, semantic recall on free text")
out.append("- **Weaknesses**: cannot follow edges; ranks by surface similarity only")
out.append("")

out.append("### 2. Graph-Enhanced Vector — two queries chained\n")
out.append("First find vector \"seeds\":")
out.append("```aql")
out.append(extract_block(SRC_DIR / "retriever_graph.py", 'SEEDS_AQL = """'))
out.append("```")
out.append("Then walk the graph from each seed:")
out.append("```aql")
out.append(extract_block(SRC_DIR / "retriever_graph.py", 'EXPAND_AQL = """'))
out.append("```")
out.append("- **Strengths**: discovers relationships vector misses; explainable via `hop` + `via`")
out.append("- **Weaknesses**: anchor docs dominate via multi-seed accumulation")
out.append("")

out.append("### 3. AQL Templates — one query *per intent*\n")
out.append("One example template — `other_films_sharing_cast`, the only retriever that nails Q4:\n")
out.append("```aql")
tpl_src = (SRC_DIR / "retriever_template.py").read_text()
m = re.search(r'name="other_films_sharing_cast".*?aql="""(.*?)"""', tpl_src, re.S)
if m:
    out.append(m.group(1).strip())
out.append("```")
out.append("- **Strengths**: deterministic; sub-ms; handles aggregation, counting, anchor exclusion")
out.append("- **Weaknesses**: only covers intents you write templates for")
out.append("")

out.append("## Python `.search()` method — same shape, very different internals\n")

out.append("### Basic — embed → vector search → return\n")
out.append("```python")
out.append('''def search(self, question: str, k: int = 5) -> list[Hit]:
    query_vector = embed_texts([question])[0]
    cursor = self.db.aql.execute(SEARCH_AQL, bind_vars={
        "query_vector": query_vector,
        "@collection": self.collection,
        "k": k,
    })
    return [Hit(score=row["score"], doc=row["doc"], collection=self.collection)
            for row in cursor]''')
out.append("```")
out.append("")

out.append("### Graph — embed → seeds → expand → dedupe + accumulate → rank\n")
out.append("```python")
out.append('''def search_all(self, question: str, k: int = 5) -> list[Hit]:
    qv = embed_texts([question])[0]
    seeds = self._vector_seeds(qv)
    expanded = self._expand(seeds)            # 1..hops graph traversal
    merged = self._dedupe_accumulate(seeds + expanded)
    merged.sort(key=lambda h: h.score, reverse=True)
    return merged[:k]

def _dedupe_accumulate(hits):
    """If a doc is reached from multiple seeds, SUM the scores."""
    merged = {}
    for h in hits:
        key = f"{h.collection}/{h.doc['_key']}"
        if key in merged:
            merged[key].score += h.score
        else:
            merged[key] = h
    return list(merged.values())''')
out.append("```")
out.append("")

out.append("### Templates — regex intent + entity extract + parameterized AQL\n")
out.append("```python")
out.append('''def search_all(self, question: str, k: int = 5) -> list[Hit]:
    t = self._pick_template(question)         # regex over triggers
    if t is None:
        return []
    params = self._extract_params(question, t) # entity name lookup
    if [p for p in t.params if p not in params]:
        return []                              # required param missing
    cursor = self.db.aql.execute(t.aql, bind_vars=params)
    return [Hit(score=1.0 - 0.05 * i, doc=row, ...) for i, row in enumerate(cursor)][:k]''')
out.append("```")
out.append("")

if all([r_basic, r_graph, r_tpl]):
    bq = by_qid(r_basic)
    gq = by_qid(r_graph)
    tq = by_qid(r_tpl)

    out.append("## Output comparison — same question, three retrievers\n")
    KEY_QS = ["q3", "q4", "q5", "q7", "q10"]
    headlines = {
        "q3": "Q3 — 1-hop lookup (all three can land it)",
        "q4": "Q4 — 2-hop anchor exclusion (the q4 — **only templates nail it**)",
        "q5": "Q5 — pure semantic (vector wins; templates can't)",
        "q7": "Q7 — aggregation (only templates give the exact count)",
        "q10": "Q10 — filter + aggregation (templates compute the answer directly)",
    }
    for qid in KEY_QS:
        q = bq.get(qid)
        if q is None:
            continue
        out.append(f"### {headlines.get(qid, qid)}\n")
        out.append(f"**Question:** *{q['question']}*  ")
        out.append(f"**Expected entities:** `{q['expected_entities']}`\n")
        out.append("| Rank | Basic Vector | Graph-Enhanced | AQL Template |")
        out.append("|---|---|---|---|")
        for i in range(3):
            row = ["#" + str(i + 1)]
            for src in (bq, gq, tq):
                r = src.get(qid)
                if not r or i >= len(r["top_k"]):
                    row.append("—")
                else:
                    h = r["top_k"][i]
                    title = h.get("title_or_name") or h.get("key") or "?"
                    row.append(f"`{title}` ({h['score']})")
            out.append("| " + " | ".join(row) + " |")
        out.append(
            f"| **hit?** | "
            f"{'OK' if bq[qid]['hit'] else 'MISS'} ({bq[qid]['latency_ms']} ms) | "
            f"{'OK' if gq[qid]['hit'] else 'MISS'} ({gq[qid]['latency_ms']} ms) | "
            f"{'OK' if tq[qid]['hit'] else 'MISS'} ({tq[qid]['latency_ms']} ms) |"
        )
        out.append("")

out.append("## Which retriever wins which question category\n")
out.append("| Question type | Best retriever | Why |")
out.append("|---|---|---|")
out.append("| **Free-text semantic** (q5, q6) | Basic Vector | Embedding similarity is the only one that grasps \"consciousness\", \"dreams\" |")
out.append("| **1-hop named lookup** (q2, q3) | Tie (all 3) | All three can land a relevant doc |")
out.append("| **2-hop with anchor exclusion** (q4) | **AQL Template** | Only this retriever encodes \"OTHER movies\" intent |")
out.append("| **Aggregation / count** (q7) | **AQL Template** | Only this retriever can compute exact counts |")
out.append("| **Filter + aggregate** (q10) | AQL Template | Computes AVG natively |")
out.append("| **Multi-hop semantic** (q8) | AQL Template | Counts directors; vector relies on text accident |")
out.append("| **Comparison** (q9) | AQL Template | Fetches BOTH movies side-by-side |")
out.append("")

out.append("## Headline insight\n")
out.append(
    "> **No single retriever wins everything.** A production GraphRAG system "
    "should be a *router* that picks the retriever based on question type. "
    "Vector for free-text semantic recall, graph traversal when relationships matter, "
    "AQL templates for structured questions (counts, averages, comparisons, anchor exclusion)."
)

out_path = BLOG_DIR / "CODE_AND_OUTPUT_COMPARISON.md"
out_path.write_text("\n".join(out))
print(f"Wrote {out_path.relative_to(ROOT)}")
print(f"  {len(out)} markdown lines")
