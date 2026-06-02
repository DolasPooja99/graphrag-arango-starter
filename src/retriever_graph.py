"""Graph-Enhanced Vector Retriever.

Strategy:
  1. Embed question, vector-search to find top-N seed docs (movies + people).
  2. For each seed, traverse 1..hops in the graph along acted_in + directed.
  3. Merge seeds + neighbors, dedupe by _id, score with hop-distance decay.
  4. Sort and return top-k.

This fixes the class of "1-hop-away" questions that pure vector search misses,
like Q4: "other movies featuring The Matrix's cast".
"""
from __future__ import annotations

from dataclasses import dataclass

from src.db import get_db
from src.embed import embed_texts


SEEDS_AQL = """
LET q = @query_vector
FOR doc IN @@collection
  FILTER HAS(doc, "embedding")
  LET score = COSINE_SIMILARITY(doc.embedding, q)
  SORT score DESC
  LIMIT @seed_k
  RETURN { id: doc._id, doc: UNSET(doc, "embedding"), score }
"""

EXPAND_AQL = """
FOR seed_id IN @seed_ids
  FOR v, e, p IN 1..@hops ANY seed_id acted_in, directed
    RETURN DISTINCT {
      id: v._id,
      doc: UNSET(v, "embedding"),
      hop: LENGTH(p.edges),
      from_seed: seed_id
    }
"""


@dataclass
class Hit:
    score: float
    doc: dict
    collection: str
    hop: int = 0
    via: str | None = None  # which seed brought us here (for explainability)

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 4),
            "collection": self.collection,
            "key": self.doc.get("_key"),
            "title_or_name": self.doc.get("title") or self.doc.get("name"),
            "hop": self.hop,
            "via": self.via,
        }


class GraphEnhancedRetriever:
    """Vector hits seeded into multi-hop graph traversal."""

    DECAY = 0.75  # score multiplier per hop

    def __init__(self, seed_k: int = 3, hops: int = 2):
        self.db = get_db(create_if_missing=False)
        self.seed_k = seed_k
        self.hops = hops

    def _vector_seeds(self, query_vector: list[float]) -> list[Hit]:
        """Top-N hits from BOTH movies and people (acts as anchors for traversal)."""
        seeds: list[Hit] = []
        for coll in ("movies", "people"):
            cursor = self.db.aql.execute(
                SEEDS_AQL,
                bind_vars={
                    "query_vector": query_vector,
                    "@collection": coll,
                    "seed_k": self.seed_k,
                },
            )
            for row in cursor:
                seeds.append(Hit(score=row["score"], doc=row["doc"], collection=coll, hop=0, via=None))
        return seeds

    def _expand(self, seeds: list[Hit]) -> list[Hit]:
        if not seeds:
            return []
        seed_ids = [f"{s.collection}/{s.doc['_key']}" for s in seeds]
        seed_score = {sid: s.score for sid, s in zip(seed_ids, seeds)}

        cursor = self.db.aql.execute(
            EXPAND_AQL,
            bind_vars={"seed_ids": seed_ids, "hops": self.hops},
        )

        expansions: list[Hit] = []
        for row in cursor:
            base = seed_score[row["from_seed"]]
            decayed = base * (self.DECAY ** row["hop"])
            coll = row["id"].split("/", 1)[0]
            expansions.append(
                Hit(
                    score=decayed,
                    doc=row["doc"],
                    collection=coll,
                    hop=row["hop"],
                    via=row["from_seed"],
                )
            )
        return expansions

    @staticmethod
    def _dedupe_accumulate(hits: list[Hit]) -> list[Hit]:
        """When the same doc is reached by multiple paths, SUM their scores.

        Intuition: if 3 different seeds all link to John Wick, John Wick is
        probably what you actually want — even if no single path scores high.
        """
        merged: dict[str, Hit] = {}
        for h in hits:
            key = f"{h.collection}/{h.doc['_key']}"
            if key in merged:
                merged[key].score += h.score
                merged[key].hop = min(merged[key].hop, h.hop)
            else:
                # shallow copy so we don't mutate the original Hit
                merged[key] = Hit(score=h.score, doc=h.doc, collection=h.collection,
                                  hop=h.hop, via=h.via)
        return list(merged.values())

    def search_all(self, question: str, k: int = 5) -> list[Hit]:
        qv = embed_texts([question])[0]
        seeds = self._vector_seeds(qv)
        expanded = self._expand(seeds)
        merged = self._dedupe_accumulate(seeds + expanded)
        merged.sort(key=lambda h: h.score, reverse=True)
        return merged[:k]


def _demo() -> None:
    r = GraphEnhancedRetriever(seed_k=3, hops=2)
    for q in [
        "What other movies feature actors who appeared in The Matrix?",
        "movies about consciousness and AI",
        "who plays Trinity in The Matrix",
    ]:
        print("\n" + "=" * 70)
        print(f"Q: {q}")
        print("-" * 70)
        for h in r.search_all(q, k=5):
            d = h.to_dict()
            via = f" via {d['via']}" if d["via"] else ""
            print(f"  {d['score']:.4f}  [{d['collection']}]  hop={d['hop']}  {d['title_or_name']}{via}")


if __name__ == "__main__":
    _demo()
