# GraphRAG on ArangoDB — 4-Day Findings

A reproducible mini-project: 3 retrievers, 10 evaluation questions, one movie knowledge graph in ArangoDB.

## TL;DR

> **No single retriever wins everything.** Vector handles semantic similarity. Graph traversal handles relationship walks. AQL templates handle aggregations, counting, and intent-aware queries. A production GraphRAG system needs all three, routed per-question.

## The Numbers

| Retriever | Hit rate @ k=5 | p50 latency | Max latency |
|---|---|---|---|
| Basic (vector only) | 9/10 (90%) | 41 ms | 2,648 ms (cold) |
| Graph-enhanced | 9/10 (90%) | 30 ms | 2,601 ms (cold) |
| AQL templates | 7/10 (70%) | 2 ms | 4 ms |

Latency numbers exclude the model-load cold start (which only Basic + Graph incur, once per process).

## Where Each Retriever Won

**Basic Vector** — semantic recall on free-text questions:
- q5 "movies about consciousness and AI" → top-1 Ex Machina at 0.41
- q6 "movie about dreams or memory" → top-1 Memento at 0.39

**Graph-Enhanced** — boosts relevant docs via shared anchors:
- Same hit rate as Basic, but scores are higher (multi-seed accumulation)
- Top-1 on q3 "actors in The Matrix" is The Matrix Reloaded — the model docs share too much context

**AQL Templates** — categorical wins:
- q4 "what OTHER movies feature actors from The Matrix" → The Matrix Reloaded + John Wick. The only retriever that handled the anchor-exclusion.
- q7 "how many sci-fi movies" → exact count via `LENGTH(FILTER ...)`
- q10 "average rating of Nolan's films" → 8.36 via `AVG(...)` traversal
- ~20x faster than vector/graph because no embedding round-trip

## Where Each Retriever Failed

**Basic + Graph missed q4** — pure vector ranks the Matrix cast docs ahead of John Wick (which has zero semantic overlap with "The Matrix"). Graph expansion finds John Wick but its decayed score is buried under multi-seed-boosted Matrix Reloaded.

**Templates missed q1, q5, q6** — no template for free-form "what is X about" or semantic recall. By design — templates encode known intents only.

## Insight Worth Tweeting

> *Pure vector RAG fails the moment the answer requires connecting concepts across documents. Graph traversal partially helps but introduces its own ranking failures (anchor-domination). The cheapest, most reliable retriever for structured questions turned out to be hand-written AQL templates with keyword-based intent matching — sub-millisecond, deterministic, auditable. The right architecture is a router that picks the retriever per question.*

## Reproduce in 60 Seconds

```bash
git clone <your-repo>
cd graphrag-arango-starter
make up         # Start ArangoDB
make load       # Build the movie graph
uv run python -m src.embed        # Generate embeddings
uv run python -m src.run_eval basic
uv run python -m src.run_eval graph
uv run python -m src.run_eval template
uv run python -m src.compare      # Final report
```

## What's Next

- Add an **LLM-driven router** that picks `basic` / `graph` / `template` per question
- Add **vector index** (`APPROX_NEAR_COSINE`) once dataset exceeds ~10k docs
- Try **LDBC SNB scale factor 1** dataset (~1M nodes) to see where each retriever's latency breaks
- Add **Text2AQL** via Claude — let an LLM generate AQL on the fly for queries no template covers

## Files in This Project

| File | Purpose |
|---|---|
| `src/db.py` | ArangoDB connection helper |
| `src/load.py` | Builds the movie knowledge graph |
| `src/embed.py` | Generates + stores embeddings |
| `src/aql_examples.py` | Day-1 hand-written AQL queries |
| `src/retriever_basic.py` | Pure-vector retriever |
| `src/retriever_graph.py` | Vector seeds + graph traversal + multi-seed accumulation |
| `src/retriever_template.py` | Keyword-based AQL template selection |
| `src/run_eval.py` | Eval harness for all retrievers |
| `src/compare.py` | 3-way markdown comparison report |
| `eval/questions.json` | The 10 evaluation questions |
| `eval/results_*.json` | Per-retriever benchmark output |
| `eval/comparison.md` | The headline output for blog |
| `blog/` | Clean logs + snapshots for screenshots |
