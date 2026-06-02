"""Basic Vector Retriever — pure vector similarity, no graph traversal.

This is Day-2's retriever and the baseline for Days 3 + 4 comparison.

Usage:
    from src.retriever_basic import BasicRetriever
    r = BasicRetriever()
    hits = r.search("movies about consciousness", k=5)
    for h in hits:
        print(h["score"], h["doc"]["title"])
"""
from __future__ import annotations

from dataclasses import dataclass

from src.db import get_db
from src.embed import embed_texts


SEARCH_AQL = """
LET q = @query_vector
FOR doc IN @@collection
  FILTER HAS(doc, "embedding")
  LET score = COSINE_SIMILARITY(doc.embedding, q)
  SORT score DESC
  LIMIT @k
  RETURN { doc: UNSET(doc, "embedding"), score }
"""


@dataclass
class Hit:
    score: float
    doc: dict
    collection: str

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 4),
            "collection": self.collection,
            "key": self.doc.get("_key"),
            "title_or_name": self.doc.get("title") or self.doc.get("name"),
        }


class BasicRetriever:
    """Pure vector search over a collection (movies or people, default: movies)."""

    def __init__(self, collection: str = "movies"):
        self.db = get_db(create_if_missing=False)
        self.collection = collection

    def search(self, question: str, k: int = 5) -> list[Hit]:
        """Embed the question, run cosine similarity, return top-k Hits."""
        query_vector = embed_texts([question])[0]
        cursor = self.db.aql.execute(
            SEARCH_AQL,
            bind_vars={
                "query_vector": query_vector,
                "@collection": self.collection,
                "k": k,
            },
        )
        return [
            Hit(score=row["score"], doc=row["doc"], collection=self.collection)
            for row in cursor
        ]

    def search_all(self, question: str, k: int = 5) -> list[Hit]:
        """Search both movies + people, merged and re-sorted by score."""
        hits = []
        for coll in ("movies", "people"):
            self.collection = coll
            hits.extend(self.search(question, k=k))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:k]


def _demo() -> None:
    """Tiny smoke test you can run directly: uv run python -m src.retriever_basic"""
    r = BasicRetriever()
    for q in [
        "movies about consciousness and AI",
        "dreams or memory",
        "who plays Trinity in The Matrix",
    ]:
        print("\n" + "=" * 70)
        print(f"Q: {q}")
        print("-" * 70)
        for h in r.search_all(q, k=3):
            d = h.to_dict()
            print(f"  {d['score']:.4f}  [{d['collection']}]  {d['title_or_name']}")


if __name__ == "__main__":
    _demo()
