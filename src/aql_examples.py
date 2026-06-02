"""Day 1: Five hand-written AQL queries you should understand cold before Day 2.

Run as:   uv run python src/aql_examples.py
"""
from __future__ import annotations

from src.db import get_db

QUERIES = [
    {"name": "Q1. Count all vertices",
     "aql": "RETURN { movies: LENGTH(movies), people: LENGTH(people) }",
     "bind": {}},
    {"name": "Q2. Find a movie by title",
     "aql": "FOR m IN movies FILTER m.title == @title RETURN m",
     "bind": {"title": "The Matrix"}},
    {"name": "Q3. 1-hop: actors in The Matrix",
     "aql": """
            FOR m IN movies FILTER m._key == "matrix"
              FOR person IN 1..1 INBOUND m acted_in
                RETURN person.name
        """,
     "bind": {}},
    {"name": "Q4. 2-hop: other movies featuring The Matrix's cast",
     "aql": """
            FOR m IN movies FILTER m._key == "matrix"
              FOR person IN 1..1 INBOUND m acted_in
                FOR other IN 1..1 OUTBOUND person acted_in
                  FILTER other._key != m._key
                  RETURN DISTINCT { actor: person.name, also_in: other.title }
        """,
     "bind": {}},
    {"name": "Q5. Aggregation: movies per genre",
     "aql": """
            FOR m IN movies
              COLLECT genre = m.genre WITH COUNT INTO n
              SORT n DESC
              RETURN { genre, count: n }
        """,
     "bind": {}},
]


def main() -> None:
    db = get_db()
    for q in QUERIES:
        print("=" * 70)
        print(q["name"])
        print("-" * 70)
        cursor = db.aql.execute(q["aql"], bind_vars=q["bind"])
        for row in cursor:
            print(" ", row)
    print("=" * 70)


if __name__ == "__main__":
    main()
