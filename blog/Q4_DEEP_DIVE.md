# Q4 Deep Dive — The One Question That Broke Two of Three Retrievers

## The question

> *What other movies feature actors who appeared in The Matrix?*

**Expected answer:** `john_wick` — Keanu Reeves was in both The Matrix and John Wick.

This is a **2-hop graph question with anchor exclusion**:

> The Matrix → its actors → their **other** movies → ✅ John Wick

## Why this question is special

Three things make Q4 brutal for naive retrievers:

1. **No vocabulary overlap** — John Wick's description ("ex-hitman, gangsters") shares ZERO words with The Matrix
2. **Multi-hop** — the answer is 2 graph edges away (movie → actor → movie)
3. **Anchor exclusion** — you must *exclude* The Matrix itself from results, even though it shares all actors with itself

## How each retriever fared

### 1. Basic Vector Retriever — MISS

```
  #1  score=0.6140  Carrie-Anne Moss  [people]
  #2  score=0.5746  Keanu Reeves  [people]
  #3  score=0.4946  Guy Pearce  [people]
  #4  score=0.4775  Joaquin Phoenix  [people]
  #5  score=0.4744  Cillian Murphy  [people]
```
  latency: **37.4 ms**  →  ❌ MISS

**Why it failed:** Vector found *Matrix actors* (Carrie-Anne, Keanu, Guy Pearce) — which is semantically related — but it has no notion of 'the question is asking about movies', and certainly no way to walk from Keanu to John Wick.

### 2. Graph-Enhanced Retriever — MISS

```
  #1  score=1.5685  hop=0  Carrie-Anne Moss
  #2  score=1.5600  hop=0  The Matrix Reloaded
  #3  score=1.5513  hop=0  Keanu Reeves
  #4  score=1.5382  hop=0  The Matrix
  #5  score=1.2999  hop=1  The Wachowskis  via movies/matrix_reloaded
```
  latency: **34.0 ms**  →  ❌ MISS

**Why it failed:** the graph *did* walk to John Wick from Keanu, but the multi-seed accumulation (Matrix is reached from Carrie-Anne + Keanu + Laurence + …) gave The Matrix and Matrix Reloaded *enormous* scores. John Wick (reached from only Keanu) ended up at rank 6+ — outside top-5.

### 3. AQL Template Retriever — HIT ✅

```
  #1  score=1.0000  The Matrix Reloaded  (other_films_sharing_cast)
  #2  score=0.9500  John Wick  (other_films_sharing_cast)
```
  latency: **2.2 ms**  →  ✅ HIT  (2.2 ms)

**Why it won:** the `other_films_sharing_cast` template encodes the *exact intent* — including the anchor exclusion (`FILTER other._key != m._key`). Regex picks up "other movies", entity matching extracts `matrix`, the AQL runs deterministically.

## The Template That Cracked It

```aql
FOR m IN movies FILTER m._key == @movie
              FOR actor IN 1..1 INBOUND m acted_in
                FOR other IN 1..1 OUTBOUND actor acted_in
                  FILTER other._key != m._key
                  COLLECT key = other._key, title = other.title WITH COUNT INTO shared
                  SORT shared DESC
                  RETURN { _key: key, title: title, shared_actors: shared, _collection: "movies" }
```

Two critical lines:

- `FOR other IN 1..1 OUTBOUND actor acted_in` — walks the second hop
- `FILTER other._key != m._key` — excludes the anchor (The Matrix itself)

And `COLLECT key = other._key WITH COUNT INTO shared / SORT shared DESC` ranks results by *how many actors* they share with the anchor — Matrix Reloaded (3 shared) > John Wick (1 shared). That ordering is the cherry on top.

## The Lesson

> **Q4 is unwinnable without encoding the intent.** Vector cannot "reason". Graph traversal can walk but cannot *exclude*. The only way to nail it cheaply is to write a template for the pattern — and then the answer is sub-millisecond, deterministic, and explainable.

Pure vector RAG is the wrong default for this class of question. Production GraphRAG needs a router.