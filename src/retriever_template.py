"""AQL Templates Retriever — keyword intent rules + entity extraction + parameterized AQL.

No LLM. Templates are selected by deterministic regex rules over the question.
Each template is a hand-crafted AQL query encoding a specific intent.

Compared to vector + graph retrievers, templates win on:
  - Aggregations  ("how many X")
  - Averages      ("avg rating of X")
  - Anchor-exclusion ("other movies featuring X's cast")
  - Counting per group
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.db import get_db


GENRES = {"sci-fi", "drama", "action", "thriller", "comedy", "horror", "romance"}


@dataclass
class Template:
    name: str
    triggers: list[str]            # regex patterns; ANY match triggers
    aql: str
    params: list[str] = field(default_factory=list)
    needs_movie: bool = False
    needs_person: bool = False
    needs_genre: bool = False


TEMPLATES: list[Template] = [
    Template(
        name="other_films_sharing_cast",
        triggers=[r"other\s+movies", r"other\s+films", r"also\s+(starred|appeared|in)"],
        aql="""
            FOR m IN movies FILTER m._key == @movie
              FOR actor IN 1..1 INBOUND m acted_in
                FOR other IN 1..1 OUTBOUND actor acted_in
                  FILTER other._key != m._key
                  COLLECT key = other._key, title = other.title WITH COUNT INTO shared
                  SORT shared DESC
                  RETURN { _key: key, title: title, shared_actors: shared, _collection: "movies" }
        """,
        params=["movie"], needs_movie=True,
    ),
    Template(
        name="count_by_genre",
        triggers=[r"how\s+many.+(sci-?fi|drama|action|thriller|comedy|horror|romance)"],
        aql="""
            LET n = LENGTH(FOR m IN movies FILTER m.genre == @genre RETURN 1)
            RETURN { _key: CONCAT("count_", @genre), genre: @genre, count: n, _collection: "result" }
        """,
        params=["genre"], needs_genre=True,
    ),
    Template(
        name="avg_rating_by_director",
        triggers=[r"average\s+rating", r"avg\s+rating", r"mean\s+rating"],
        aql="""
            FOR p IN people FILTER p._key == @person
              LET ratings = (FOR m IN 1..1 OUTBOUND p directed RETURN m.rating)
              RETURN {
                _key: p._key,
                director: p.name,
                n_films: LENGTH(ratings),
                avg_rating: AVG(ratings),
                _collection: "people"
              }
        """,
        params=["person"], needs_person=True,
    ),
    Template(
        name="most_prolific_director",
        triggers=[r"which\s+director.+most", r"most\s+(prolific|movies)"],
        aql="""
            FOR p IN people
              LET n = LENGTH(FOR m IN 1..1 OUTBOUND p directed RETURN 1)
              FILTER n > 0
              SORT n DESC
              LIMIT 5
              RETURN { _key: p._key, director: p.name, n_films: n, _collection: "people" }
        """,
    ),
    Template(
        name="actors_of_movie",
        triggers=[r"who\s+(acted|are\s+the\s+(main\s+)?actors|stars).*in", r"cast\s+of"],
        aql="""
            FOR m IN movies FILTER m._key == @movie
              FOR p IN 1..1 INBOUND m acted_in
                RETURN { _key: p._key, name: p.name, _collection: "people" }
        """,
        params=["movie"], needs_movie=True,
    ),
    Template(
        name="director_of_movie",
        triggers=[r"who\s+directed", r"director\s+of"],
        aql="""
            FOR m IN movies FILTER m._key == @movie
              FOR p IN 1..1 INBOUND m directed
                RETURN { _key: p._key, name: p.name, _collection: "people" }
        """,
        params=["movie"], needs_movie=True,
    ),
    Template(
        name="filmography_of_person",
        triggers=[r"what\s+(movies|films).+\b(acted|starred|appeared)\b",
                  r"filmography"],
        aql="""
            FOR p IN people FILTER p._key == @person
              FOR m IN 1..1 OUTBOUND p acted_in
                RETURN { _key: m._key, title: m.title, year: m.year, _collection: "movies" }
        """,
        params=["person"], needs_person=True,
    ),
    Template(
        name="films_by_director",
        triggers=[r"(films|movies)\s+by\s+\w+", r"directed\s+by"],
        aql="""
            FOR p IN people FILTER p._key == @person
              FOR m IN 1..1 OUTBOUND p directed
                SORT m.year ASC
                RETURN { _key: m._key, title: m.title, year: m.year, rating: m.rating, _collection: "movies" }
        """,
        params=["person"], needs_person=True,
    ),
    Template(
        name="compare_two_movies",
        triggers=[r"compare\s+\w+\s+and\s+\w+"],
        aql="""
            FOR m IN movies FILTER m._key IN @movies
              RETURN { _key: m._key, title: m.title, year: m.year, genre: m.genre, rating: m.rating, _collection: "movies" }
        """,
        params=["movies"], needs_movie=True,  # special: we extract a LIST of movies
    ),
]


@dataclass
class Hit:
    score: float
    doc: dict
    collection: str
    template: str | None = None

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 4),
            "collection": self.collection,
            "key": self.doc.get("_key"),
            "title_or_name": self.doc.get("title") or self.doc.get("name") or self.doc.get("director"),
            "template": self.template,
        }


class AQLTemplateRetriever:
    def __init__(self):
        self.db = get_db(create_if_missing=False)
        self.templates = TEMPLATES
        self._movies_by_title = {
            d["title"].lower(): d["_key"] for d in self.db.collection("movies").all()
        }
        self._people_by_name = {
            d["name"].lower(): d["_key"] for d in self.db.collection("people").all()
        }

    def _pick_template(self, question: str) -> Template | None:
        q = question.lower()
        for t in self.templates:
            for pattern in t.triggers:
                if re.search(pattern, q):
                    return t
        return None

    def _extract_params(self, question: str, t: Template) -> dict:
        q = question.lower()
        params: dict = {}

        if t.needs_movie and t.name == "compare_two_movies":
            # special: collect all movie keys mentioned
            keys = [k for title, k in self._movies_by_title.items() if title in q]
            if len(keys) >= 2:
                params["movies"] = keys
        elif t.needs_movie:
            matches = [(title, k) for title, k in self._movies_by_title.items() if title in q]
            if matches:
                matches.sort(key=lambda x: -len(x[0]))
                params["movie"] = matches[0][1]

        if t.needs_person:
            best = None
            for name, key in self._people_by_name.items():
                if name in q:
                    if best is None or len(name) > len(best[0]):
                        best = (name, key)
            if best is None:
                # try last-token match (e.g. "nolan" -> Christopher Nolan)
                for name, key in self._people_by_name.items():
                    last = name.split()[-1] if name else ""
                    if last and re.search(rf"\b{re.escape(last)}\b", q):
                        best = (last, key)
                        break
            if best:
                params["person"] = best[1]

        if t.needs_genre:
            for g in GENRES:
                if g in q:
                    params["genre"] = g
                    break

        return params

    def search_all(self, question: str, k: int = 5) -> list[Hit]:
        t = self._pick_template(question)
        if t is None:
            return []
        params = self._extract_params(question, t)
        missing = [p for p in t.params if p not in params]
        if missing:
            return []

        cursor = self.db.aql.execute(t.aql, bind_vars=params)
        hits: list[Hit] = []
        for i, row in enumerate(cursor):
            hits.append(
                Hit(
                    score=1.0 - 0.05 * i,
                    doc=row,
                    collection=row.get("_collection", "result"),
                    template=t.name,
                )
            )
        return hits[:k]


def _demo() -> None:
    r = AQLTemplateRetriever()
    for q in [
        "Who are the main actors in The Matrix?",
        "What other movies feature actors who appeared in The Matrix?",
        "How many sci-fi movies are in the dataset?",
        "What is the average rating of Christopher Nolan's films in the dataset?",
        "Which director made the most movies about non-linear time or memory?",
        "Compare Inception and Interstellar.",
    ]:
        print("\n" + "=" * 70)
        print(f"Q: {q}")
        t = r._pick_template(q)
        if t:
            params = r._extract_params(q, t)
            print(f"   template: {t.name}  params: {params}")
        else:
            print(f"   template: <none>")
        print("-" * 70)
        for h in r.search_all(q, k=5):
            d = h.to_dict()
            print(f"  {d['score']:.3f}  [{d['collection']}]  {d['title_or_name']}  ({d['template']})")


if __name__ == "__main__":
    _demo()
