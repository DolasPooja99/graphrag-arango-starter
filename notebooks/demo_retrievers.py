"""Interactive demo — run each cell with `Shift+Enter` (or click "Run Cell" above each `# %%`).

This file is designed for a live mentor walkthrough.
Each cell is a discrete teaching moment. Narrate, run, observe, move on.

Tip: split the editor (View → Editor Layout → Two Columns) and keep the
ArangoDB Web UI open in your browser at http://localhost:8529
"""

# %% Cell 1 — Imports & sanity check
# Narrate: "First let's confirm the DB and dataset are alive."
from src.db import get_db

db = get_db(create_if_missing=False)
print(f"Connected to '{db.name}'")
print(f"Movies: {db.collection('movies').count()}, People: {db.collection('people').count()}")


# %% Cell 2 — Pick a question to play with
# Narrate: "We'll use the same question for all 3 retrievers to compare apples-to-apples."
QUESTION = "What other movies feature actors who appeared in The Matrix?"
print(f"Q: {QUESTION}")


# %% Cell 3 — Basic Vector Retriever
# Narrate: "Pure cosine similarity. No graph reasoning."
from src.retriever_basic import BasicRetriever

basic = BasicRetriever()
basic_hits = basic.search_all(QUESTION, k=5)

print("=== BASIC VECTOR ===")
for h in basic_hits:
    d = h.to_dict()
    print(f"  {d['score']:.3f}  [{d['collection']}]  {d['title_or_name']}")
# Observe: actors of Matrix show up. John Wick? Probably not in top-5.


# %% Cell 4 — Inspect what the embedding actually is
# Narrate: "Let's peek under the hood. Every doc has a 384-dim vector."
matrix = db.collection("movies").get("matrix")
print(f"Matrix has {len(matrix['embedding'])} dimensions in its embedding")
print(f"First 5 values: {matrix['embedding'][:5]}")


# %% Cell 5 — Graph-Enhanced Retriever
# Narrate: "Now vector seeds + multi-hop traversal + multi-seed accumulation."
from src.retriever_graph import GraphEnhancedRetriever

graph = GraphEnhancedRetriever(seed_k=3, hops=2)
graph_hits = graph.search_all(QUESTION, k=5)

print("=== GRAPH-ENHANCED ===")
for h in graph_hits:
    d = h.to_dict()
    via = f"  via {d['via']}" if d['via'] else ""
    print(f"  {d['score']:.3f}  hop={d['hop']}  [{d['collection']}]  {d['title_or_name']}{via}")
# Observe: more docs surface via graph. But John Wick still might not crack top-5.


# %% Cell 6 — Inspect the graph traversal AQL directly
# Narrate: "This is what AQL does behind the scenes — a 2-hop walk."
seeds_query = """
FOR m IN movies FILTER m._key == "matrix"
  FOR actor IN 1..1 INBOUND m acted_in
    FOR other IN 1..1 OUTBOUND actor acted_in
      FILTER other._key != m._key
      RETURN DISTINCT { actor: actor.name, also_in: other.title }
"""
for row in db.aql.execute(seeds_query):
    print(row)
# Observe: John Wick is right there, 2 hops away. The retriever just struggled to rank it.


# %% Cell 7 — AQL Templates Retriever
# Narrate: "Hand-crafted AQL queries, picked by regex intent. No LLM."
from src.retriever_template import AQLTemplateRetriever

tpl = AQLTemplateRetriever()
tpl_hits = tpl.search_all(QUESTION, k=5)

print("=== AQL TEMPLATES ===")
for h in tpl_hits:
    d = h.to_dict()
    print(f"  {d['score']:.3f}  [{d['collection']}]  {d['title_or_name']}  ({d['template']})")
# Observe: John Wick appears. Sub-millisecond. The template knew the intent.


# %% Cell 8 — Compare timing
# Narrate: "Let's quantify the latency difference."
import time

def time_retriever(name, retriever, q, n=5):
    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        retriever.search_all(q, k=5)
        times.append((time.perf_counter() - t0) * 1000)
    avg = sum(times) / len(times)
    print(f"  {name:20s} avg over {n} runs: {avg:6.1f} ms")

time_retriever("BasicRetriever",      basic, QUESTION)
time_retriever("GraphEnhanced",       graph, QUESTION)
time_retriever("AQLTemplate",         tpl,   QUESTION)


# %% Cell 9 — Try a question vector wins
# Narrate: "Templates don't help when the question is pure semantic."
SEMANTIC_Q = "Which movies explore artificial intelligence and consciousness?"

print(f"Q: {SEMANTIC_Q}\n")
print("--- basic ---")
for h in basic.search_all(SEMANTIC_Q, k=3):
    print(f"  {h.to_dict()['title_or_name']}")
print("--- templates ---")
hits = tpl.search_all(SEMANTIC_Q, k=3)
if not hits:
    print("  (no template matched — fell through)")
else:
    for h in hits:
        print(f"  {h.to_dict()['title_or_name']}")


# %% Cell 10 — The takeaway
# Narrate: "Each retriever has a clear lane. A router is the real architecture."
print("""
Summary:
  - Vector wins on free-text semantic recall   (q5, q6)
  - Graph wins when relationships matter       (q3, q4 helps)
  - Templates win on structured + aggregation  (q4 anchor exclusion, q7 count, q10 avg)

The thesis: production GraphRAG needs a router, not one strategy.
""")
