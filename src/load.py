"""Build the movie knowledge graph in ArangoDB.

Idempotent: drops existing collections in the project DB and recreates them.
Run as:    uv run python src/load.py
"""
from __future__ import annotations

from src.db import get_db

MOVIES = [
    {"_key": "matrix", "title": "The Matrix", "year": 1999, "genre": "sci-fi",
     "rating": 8.7,
     "description": "A computer hacker learns reality is a simulation and joins a rebellion against the machines controlling humanity."},
    {"_key": "matrix_reloaded", "title": "The Matrix Reloaded", "year": 2003, "genre": "sci-fi",
     "rating": 7.2,
     "description": "Neo and his allies race to save Zion from an army of Sentinels while uncovering deeper truths about the Matrix."},
    {"_key": "inception", "title": "Inception", "year": 2010, "genre": "sci-fi",
     "rating": 8.8,
     "description": "A thief who steals corporate secrets through dream-sharing technology is given the task of planting an idea into a CEO's mind."},
    {"_key": "interstellar", "title": "Interstellar", "year": 2014, "genre": "sci-fi",
     "rating": 8.6,
     "description": "A team of explorers travels through a wormhole in space to save humanity from a dying Earth."},
    {"_key": "memento", "title": "Memento", "year": 2000, "genre": "thriller",
     "rating": 8.4,
     "description": "A man with short-term memory loss attempts to track down his wife's killer using notes and tattoos."},
    {"_key": "john_wick", "title": "John Wick", "year": 2014, "genre": "action",
     "rating": 7.4,
     "description": "An ex-hitman returns to the underworld to seek revenge against the gangsters who killed his dog."},
    {"_key": "dark_knight", "title": "The Dark Knight", "year": 2008, "genre": "action",
     "rating": 9.0,
     "description": "Batman faces the Joker, an anarchist criminal mastermind who plunges Gotham City into chaos."},
    {"_key": "oppenheimer", "title": "Oppenheimer", "year": 2023, "genre": "drama",
     "rating": 8.3,
     "description": "The story of J. Robert Oppenheimer and his role in the development of the atomic bomb during World War II."},
    {"_key": "her", "title": "Her", "year": 2013, "genre": "drama",
     "rating": 8.0,
     "description": "A lonely writer develops an unlikely relationship with an artificially intelligent operating system."},
    {"_key": "ex_machina", "title": "Ex Machina", "year": 2014, "genre": "sci-fi",
     "rating": 7.7,
     "description": "A programmer is invited to administer the Turing test to an intelligent humanoid robot."},
]

PEOPLE = [
    {"_key": "keanu", "name": "Keanu Reeves", "born": 1964,
     "bio": "Canadian actor known for action and science fiction roles."},
    {"_key": "carrie_anne", "name": "Carrie-Anne Moss", "born": 1967,
     "bio": "Canadian actress best known for playing Trinity in The Matrix films."},
    {"_key": "laurence", "name": "Laurence Fishburne", "born": 1961,
     "bio": "American actor known for his commanding presence and distinctive voice."},
    {"_key": "wachowskis", "name": "The Wachowskis", "born": 1965,
     "bio": "American filmmaking siblings known for science fiction and action films."},
    {"_key": "leo", "name": "Leonardo DiCaprio", "born": 1974,
     "bio": "American actor known for his work in biographical and period films."},
    {"_key": "nolan", "name": "Christopher Nolan", "born": 1970,
     "bio": "British-American filmmaker known for non-linear storytelling and ambitious blockbusters."},
    {"_key": "matt_mcc", "name": "Matthew McConaughey", "born": 1969,
     "bio": "American actor with a wide range from romantic comedies to dramatic roles."},
    {"_key": "guy_pearce", "name": "Guy Pearce", "born": 1967,
     "bio": "Australian actor known for intense character roles."},
    {"_key": "bale", "name": "Christian Bale", "born": 1974,
     "bio": "Welsh actor renowned for his physical transformations for roles."},
    {"_key": "heath", "name": "Heath Ledger", "born": 1979,
     "bio": "Australian actor best known for his Oscar-winning portrayal of the Joker."},
    {"_key": "cillian", "name": "Cillian Murphy", "born": 1976,
     "bio": "Irish actor known for both leading and character roles in critically acclaimed films."},
    {"_key": "scarlett", "name": "Scarlett Johansson", "born": 1984,
     "bio": "American actress known for diverse roles in indie and blockbuster films."},
    {"_key": "joaquin", "name": "Joaquin Phoenix", "born": 1974,
     "bio": "American actor known for unconventional and intense performances."},
    {"_key": "jonze", "name": "Spike Jonze", "born": 1969,
     "bio": "American filmmaker known for inventive, emotionally rich films."},
    {"_key": "garland", "name": "Alex Garland", "born": 1970,
     "bio": "British novelist and filmmaker known for cerebral science fiction."},
    {"_key": "alicia", "name": "Alicia Vikander", "born": 1988,
     "bio": "Swedish actress known for dramatic and emotionally complex roles."},
    {"_key": "stahelski", "name": "Chad Stahelski", "born": 1968,
     "bio": "American filmmaker and former stunt coordinator, director of the John Wick films."},
]

ACTED_IN = [
    ("keanu", "matrix"), ("carrie_anne", "matrix"), ("laurence", "matrix"),
    ("keanu", "matrix_reloaded"), ("carrie_anne", "matrix_reloaded"), ("laurence", "matrix_reloaded"),
    ("leo", "inception"),
    ("matt_mcc", "interstellar"),
    ("guy_pearce", "memento"),
    ("keanu", "john_wick"),
    ("bale", "dark_knight"), ("heath", "dark_knight"),
    ("cillian", "oppenheimer"),
    ("scarlett", "her"), ("joaquin", "her"),
    ("alicia", "ex_machina"),
]

DIRECTED = [
    ("wachowskis", "matrix"),
    ("wachowskis", "matrix_reloaded"),
    ("nolan", "inception"),
    ("nolan", "interstellar"),
    ("nolan", "memento"),
    ("nolan", "dark_knight"),
    ("nolan", "oppenheimer"),
    ("jonze", "her"),
    ("garland", "ex_machina"),
    ("stahelski", "john_wick"),
]


def main() -> None:
    db = get_db()
    print(f"Connected to database '{db.name}'")

    for name in ("acted_in", "directed", "people", "movies"):
        if db.has_collection(name):
            db.delete_collection(name)
            print(f"  dropped {name}")

    movies = db.create_collection("movies")
    people = db.create_collection("people")
    acted = db.create_collection("acted_in", edge=True)
    directed = db.create_collection("directed", edge=True)

    movies.insert_many(MOVIES)
    people.insert_many(PEOPLE)
    print(f"  inserted {len(MOVIES)} movies, {len(PEOPLE)} people")

    acted.insert_many([
        {"_from": f"people/{p}", "_to": f"movies/{m}"} for p, m in ACTED_IN
    ])
    directed.insert_many([
        {"_from": f"people/{p}", "_to": f"movies/{m}"} for p, m in DIRECTED
    ])
    print(f"  inserted {len(ACTED_IN)} acted_in, {len(DIRECTED)} directed edges")

    graph_name = "movie_graph"
    if db.has_graph(graph_name):
        db.delete_graph(graph_name)
    graph = db.create_graph(graph_name)
    graph.create_edge_definition(
        edge_collection="acted_in",
        from_vertex_collections=["people"],
        to_vertex_collections=["movies"],
    )
    graph.create_edge_definition(
        edge_collection="directed",
        from_vertex_collections=["people"],
        to_vertex_collections=["movies"],
    )
    print(f"  created named graph '{graph_name}'")

    print("\nDone. Open http://localhost:8529 to explore.")


if __name__ == "__main__":
    main()
