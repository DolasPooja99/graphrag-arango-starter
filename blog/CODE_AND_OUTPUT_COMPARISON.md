# Code + Output Comparison: 3 GraphRAG Retrievers on ArangoDB

Side-by-side: how each retriever is built, and how each answers the same questions.

## At a glance

| Retriever | Strategy | Lines | Hit rate | p50 latency |
|---|---|---|---|---|
| **Basic Vector** | pure cosine similarity | 78 | 9/10 (90%) | 36.5 ms |
| **Graph-Enhanced** | vector seeds + multi-hop traversal | 134 | 9/10 (90%) | 32.5 ms |
| **AQL Templates** | keyword intent + parameterized AQL | 236 | 7/10 (70%) | 1.4 ms |

## Core AQL side-by-side

All three retrievers ultimately execute AQL — but they encode very different intents.

### 1. Basic Vector Retriever — one query, no graph

```aql
LET q = @query_vector
FOR doc IN @@collection
  FILTER HAS(doc, "embedding")
  LET score = COSINE_SIMILARITY(doc.embedding, q)
  SORT score DESC
  LIMIT @k
  RETURN { doc: UNSET(doc, "embedding"), score }
```
- **Strengths**: simplest, semantic recall on free text
- **Weaknesses**: cannot follow edges; ranks by surface similarity only

### 2. Graph-Enhanced Vector — two queries chained

First find vector "seeds":
```aql
LET q = @query_vector
FOR doc IN @@collection
  FILTER HAS(doc, "embedding")
  LET score = COSINE_SIMILARITY(doc.embedding, q)
  SORT score DESC
  LIMIT @seed_k
  RETURN { id: doc._id, doc: UNSET(doc, "embedding"), score }
```
Then walk the graph from each seed:
```aql
FOR seed_id IN @seed_ids
  FOR v, e, p IN 1..@hops ANY seed_id acted_in, directed
    RETURN DISTINCT {
      id: v._id,
      doc: UNSET(v, "embedding"),
      hop: LENGTH(p.edges),
      from_seed: seed_id
    }
```
- **Strengths**: discovers relationships vector misses; explainable via `hop` + `via`
- **Weaknesses**: anchor docs dominate via multi-seed accumulation

### 3. AQL Templates — one query *per intent*

One example template — `other_films_sharing_cast`, the only retriever that nails Q4:

```aql
FOR m IN movies FILTER m._key == @movie
              FOR actor IN 1..1 INBOUND m acted_in
                FOR other IN 1..1 OUTBOUND actor acted_in
                  FILTER other._key != m._key
                  COLLECT key = other._key, title = other.title WITH COUNT INTO shared
                  SORT shared DESC
                  RETURN { _key: key, title: title, shared_actors: shared, _collection: "movies" }
```
- **Strengths**: deterministic; sub-ms; handles aggregation, counting, anchor exclusion
- **Weaknesses**: only covers intents you write templates for

## Python `.search()` method — same shape, very different internals

### Basic — embed → vector search → return

```python
def search(self, question: str, k: int = 5) -> list[Hit]:
    query_vector = embed_texts([question])[0]
    cursor = self.db.aql.execute(SEARCH_AQL, bind_vars={
        "query_vector": query_vector,
        "@collection": self.collection,
        "k": k,
    })
    return [Hit(score=row["score"], doc=row["doc"], collection=self.collection)
            for row in cursor]
```

### Graph — embed → seeds → expand → dedupe + accumulate → rank

```python
def search_all(self, question: str, k: int = 5) -> list[Hit]:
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
    return list(merged.values())
```

### Templates — regex intent + entity extract + parameterized AQL

```python
def search_all(self, question: str, k: int = 5) -> list[Hit]:
    t = self._pick_template(question)         # regex over triggers
    if t is None:
        return []
    params = self._extract_params(question, t) # entity name lookup
    if [p for p in t.params if p not in params]:
        return []                              # required param missing
    cursor = self.db.aql.execute(t.aql, bind_vars=params)
    return [Hit(score=1.0 - 0.05 * i, doc=row, ...) for i, row in enumerate(cursor)][:k]
```

## Output comparison — same question, three retrievers

### Q3 — 1-hop lookup (all three can land it)

**Question:** *Who are the main actors in The Matrix?*  
**Expected entities:** `['keanu', 'carrie_anne', 'laurence']`

| Rank | Basic Vector | Graph-Enhanced | AQL Template |
|---|---|---|---|
| #1 | `Carrie-Anne Moss` (0.5637) | `The Matrix Reloaded` (1.6573) | `Laurence Fishburne` (1.0) |
| #2 | `The Matrix Reloaded` (0.5598) | `Carrie-Anne Moss` (1.6451) | `Carrie-Anne Moss` (0.95) |
| #3 | `Keanu Reeves` (0.5442) | `Keanu Reeves` (1.6365) | `Keanu Reeves` (0.9) |
| **hit?** | OK (37.8 ms) | OK (32.3 ms) | OK (1.5 ms) |

### Q4 — 2-hop anchor exclusion (the q4 — **only templates nail it**)

**Question:** *What other movies feature actors who appeared in The Matrix?*  
**Expected entities:** `['john_wick']`

| Rank | Basic Vector | Graph-Enhanced | AQL Template |
|---|---|---|---|
| #1 | `Carrie-Anne Moss` (0.614) | `Carrie-Anne Moss` (1.5685) | `The Matrix Reloaded` (1.0) |
| #2 | `Keanu Reeves` (0.5746) | `The Matrix Reloaded` (1.56) | `John Wick` (0.95) |
| #3 | `Guy Pearce` (0.4946) | `Keanu Reeves` (1.5513) | — |
| **hit?** | MISS (37.4 ms) | MISS (34.0 ms) | OK (2.2 ms) |

### Q5 — pure semantic (vector wins; templates can't)

**Question:** *Which movies explore artificial intelligence and consciousness?*  
**Expected entities:** `['matrix', 'her', 'ex_machina']`

| Rank | Basic Vector | Graph-Enhanced | AQL Template |
|---|---|---|---|
| #1 | `Ex Machina` (0.4053) | `Ex Machina` (0.6872) | — |
| #2 | `The Matrix` (0.3953) | `Alex Garland` (0.6799) | — |
| #3 | `Christopher Nolan` (0.378) | `The Matrix` (0.6464) | — |
| **hit?** | OK (34.4 ms) | OK (31.6 ms) | MISS (0.0 ms) |

### Q7 — aggregation (only templates give the exact count)

**Question:** *How many sci-fi movies are in the dataset?*  
**Expected entities:** `[]`

| Rank | Basic Vector | Graph-Enhanced | AQL Template |
|---|---|---|---|
| #1 | `The Wachowskis` (0.3568) | `The Wachowskis` (0.8681) | `count_sci-fi` (1.0) |
| #2 | `Keanu Reeves` (0.3487) | `Keanu Reeves` (0.8645) | — |
| #3 | `Christopher Nolan` (0.2784) | `The Matrix Reloaded` (0.8583) | — |
| **hit?** | OK (46.0 ms) | OK (36.1 ms) | OK (1.2 ms) |

### Q10 — filter + aggregation (templates compute the answer directly)

**Question:** *What is the average rating of Christopher Nolan's films in the dataset?*  
**Expected entities:** `['nolan']`

| Rank | Basic Vector | Graph-Enhanced | AQL Template |
|---|---|---|---|
| #1 | `Christopher Nolan` (0.5588) | `Christopher Nolan` (0.9952) | `Christopher Nolan` (1.0) |
| #2 | `Keanu Reeves` (0.3108) | `Interstellar` (0.9185) | — |
| #3 | `Matthew McConaughey` (0.2932) | `Matthew McConaughey` (0.7376) | — |
| **hit?** | OK (34.4 ms) | OK (32.2 ms) | OK (1.6 ms) |

## Which retriever wins which question category

| Question type | Best retriever | Why |
|---|---|---|
| **Free-text semantic** (q5, q6) | Basic Vector | Embedding similarity is the only one that grasps "consciousness", "dreams" |
| **1-hop named lookup** (q2, q3) | Tie (all 3) | All three can land a relevant doc |
| **2-hop with anchor exclusion** (q4) | **AQL Template** | Only this retriever encodes "OTHER movies" intent |
| **Aggregation / count** (q7) | **AQL Template** | Only this retriever can compute exact counts |
| **Filter + aggregate** (q10) | AQL Template | Computes AVG natively |
| **Multi-hop semantic** (q8) | AQL Template | Counts directors; vector relies on text accident |
| **Comparison** (q9) | AQL Template | Fetches BOTH movies side-by-side |

## Headline insight

> **No single retriever wins everything.** A production GraphRAG system should be a *router* that picks the retriever based on question type. Vector for free-text semantic recall, graph traversal when relationships matter, AQL templates for structured questions (counts, averages, comparisons, anchor exclusion).