"""Generate sentence-transformer embeddings for movies + people and store them back on each document.

Run as:    uv run python -m src.embed

What it does:
  1. Loads the all-MiniLM-L6-v2 model (384-dim, free, local).
  2. For each movie:    text = title + ". " + description
  3. For each person:   text = name  + ". " + bio
  4. Embeds in batches and PATCHes each doc with `embedding` field.

Idempotent: re-running just overwrites the embedding field.
"""
from __future__ import annotations

import time

from sentence_transformers import SentenceTransformer

from src.db import get_db

MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIM = 384

_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    """Lazy-load the model. Cached for reuse across calls."""
    global _model
    if _model is None:
        print(f"Loading model '{MODEL_NAME}' (first run downloads ~90MB)...")
        _model = SentenceTransformer(MODEL_NAME)
        print(f"  loaded. embedding dim = {_model.get_sentence_embedding_dimension()}")
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Encode a batch of texts into normalized float vectors."""
    model = get_model()
    arr = model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
    return arr.tolist()


def _movie_text(doc: dict) -> str:
    return f"{doc['title']}. {doc.get('description', '')}".strip()


def _person_text(doc: dict) -> str:
    return f"{doc['name']}. {doc.get('bio', '')}".strip()


def _embed_collection(db, collection_name: str, text_fn, batch_size: int = 32) -> int:
    coll = db.collection(collection_name)
    docs = list(coll.all())
    print(f"\n  collection '{collection_name}': {len(docs)} docs")

    embedded = 0
    for start in range(0, len(docs), batch_size):
        batch = docs[start : start + batch_size]
        texts = [text_fn(d) for d in batch]
        vectors = embed_texts(texts)

        for doc, vec in zip(batch, vectors):
            coll.update({"_key": doc["_key"], "embedding": vec})
            embedded += 1
        print(f"    {embedded}/{len(docs)} embedded")
    return embedded


def main() -> None:
    db = get_db(create_if_missing=False)
    print(f"Connected to '{db.name}'")

    t0 = time.perf_counter()
    n_movies = _embed_collection(db, "movies", _movie_text)
    n_people = _embed_collection(db, "people", _person_text)
    elapsed = time.perf_counter() - t0
    print(
        f"\nDone. Embedded {n_movies} movies + {n_people} people "
        f"in {elapsed:.1f}s using {MODEL_NAME}."
    )

    sample = db.collection("movies").get("matrix")
    print("\nSanity check (movies/matrix):")
    print(f"  title:     {sample['title']}")
    print(f"  embedding: list of {len(sample['embedding'])} floats")
    print(f"  first 4:   {sample['embedding'][:4]}")


if __name__ == "__main__":
    main()
