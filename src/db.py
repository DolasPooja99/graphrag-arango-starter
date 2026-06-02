"""ArangoDB connection helper. Single source of truth for DB access."""
from __future__ import annotations

import os
from arango import ArangoClient
from arango.database import StandardDatabase

DB_NAME = os.getenv("ARANGO_DB", "graphrag")
HOST = os.getenv("ARANGO_HOST", "http://localhost:8529")
USER = os.getenv("ARANGO_USER", "root")
PASSWORD = os.getenv("ARANGO_PASSWORD", "arangopw")


def get_client() -> ArangoClient:
    return ArangoClient(hosts=HOST)


def get_db(create_if_missing: bool = True) -> StandardDatabase:
    """Return a connection to the project database, creating it if needed."""
    client = get_client()
    sys_db = client.db("_system", username=USER, password=PASSWORD)
    if create_if_missing and not sys_db.has_database(DB_NAME):
        sys_db.create_database(DB_NAME)
    return client.db(DB_NAME, username=USER, password=PASSWORD)


if __name__ == "__main__":
    db = get_db()
    print(f"Connected to database: {db.name}")
    print(f"Collections: {[c['name'] for c in db.collections() if not c['name'].startswith('_')]}")
