# GraphRAG Retrievers — Concise Report

## Stack
- **Database:** ArangoDB 3.12 (Docker, single node)
- **Query language:** AQL
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2`, 384-dim, local
- **Repo:** [github.com/DolasPooja99/graphrag-retrievers](https://github.com/DolasPooja99/graphrag-retrievers)

## Dataset
- 10 movies + 17 people
- Edges: `acted_in` (16), `directed` (10), 1 named graph `movie_graph`

## Metrics
| Metric | Definition |
|---|---|
| **Hit rate @ k=5** | % of questions where any expected entity is in top-5 |
| **p50 latency** | Median per-question response time (ms) |
| **Max latency** | Worst-case (cold model load) |
| **Per-question top-5** | Qualitative review of result ordering |

## Questions I Tried (10)

| # | Question | Category |
|---|---|---|
| Q1 | What is The Matrix about? | lookup |
| Q2 | Who directed Inception? | lookup |
| Q3 | Who are the main actors in The Matrix? | 1-hop |
| Q4 | What other movies feature actors who appeared in The Matrix? | 2-hop + anchor exclude |
| Q5 | Which movies explore artificial intelligence and consciousness? | semantic |
| Q6 | Recommend a movie about dreams or memory. | semantic |
| Q7 | How many sci-fi movies are in the dataset? | aggregation |
| Q8 | Which director made the most movies about non-linear time or memory? | multi-hop-semantic |
| Q9 | Compare Inception and Interstellar. | comparison |
| Q10 | What is the average rating of Christopher Nolan's films in the dataset? | filter + aggregate |

## Retrievers

### 1. Basic Vector
- **How it works:** Embed query → `COSINE_SIMILARITY` across all docs → sort → top-5
- **Plus:** Handles open-ended semantic questions (themes, recommendations)
- **Break:** No edge traversal, no aggregation, no anchor exclusion; surface-vocabulary trap (e.g., "cerebral" matches "consciousness")
- **Numbers:** 9/10 hits · p50 **36.5 ms**
- **Failed on Q4:** retrieved `Carrie-Anne Moss, Keanu Reeves, Guy Pearce` (Matrix's actors) — expected `John Wick`. Vector cannot walk from Keanu to John Wick.

### 2. Graph-Enhanced Vector
- **How it works:** Vector top-k seeds → 1–2 hop traversal on `acted_in`/`directed` → score = `seed × 0.75^hop`, accumulated across paths → top-5
- **Plus:** Surfaces graph-connected docs vector misses (multi-hop relationships)
- **Break:** Multi-seed accumulation boosts the *anchor itself*, killing anchor-exclusion queries; cannot aggregate; inherits vector's noise
- **Numbers:** 9/10 hits · p50 **32.5 ms**
- **Failed on Q4:** retrieved `Carrie-Anne Moss, The Matrix Reloaded, Keanu Reeves, The Matrix` — expected `John Wick`. Graph did reach John Wick but its single-path score (0.43) was crushed by Matrix's multi-seed score (1.54).

### 3. AQL Templates
- **How it works:** Regex intent matching → entity extraction → parameterized AQL → top-5 (7 templates)
- **Plus:** Deterministic; computes exact aggregations (`COUNT`, `AVG`); encodes anchor exclusion; ~25× faster
- **Break:** No template = no answer; brittle to paraphrase; covers only hand-written intents
- **Numbers:** 7/10 hits · p50 **1.4 ms**
- **Failed on Q1, Q5, Q6:** returned empty (no matching template). Example Q1: expected `The Matrix` description; templates have no "what is X about" pattern.

## Conclusion

No single retriever wins all categories. Vector + Graph share failure modes (cannot aggregate, cannot encode intent); Templates have the inverse profile (cannot do semantic recall) but rescue every aggregation and anchor-exclusion question. Each retriever's break point is another retriever's plus point — the architectural takeaway is that a **query router** selecting the retriever per question category combines all three strengths in one system.
