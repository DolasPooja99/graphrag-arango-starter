# GraphRAG on ArangoDB — Starter Kit

A 4-day intensive build implementing **3 GraphRAG retrievers** on ArangoDB and comparing them on a small movie knowledge graph.

> Why this exists: the public GraphRAG ecosystem is overwhelmingly Neo4j-centric. This repo demonstrates the same patterns natively on ArangoDB using AQL.

## What's Inside

| Day | Retriever | Strategy |
|-----|-----------|----------|
| 1   | (foundations) | AQL fluency + dataset + 10 eval questions |
| 2   | Basic Vector Retriever | Pure vector similarity over chunk embeddings |
| 3   | Graph-Enhanced Vector | Vector hits + multi-hop graph traversal |
| 4   | AQL Templates Retriever | LLM picks a parameterized AQL query |

## Quick Start

```bash
# 1. Start ArangoDB (assumes Docker is running)
docker run -d --name arango -e ARANGO_ROOT_PASSWORD=arangopw -p 8529:8529 arangodb:3.12

# 2. Verify
curl -u root:arangopw http://localhost:8529/_api/version

# 3. Load the sample dataset
uv run python src/load.py

# 4. Try the AQL examples
uv run python src/aql_examples.py
```

ArangoDB Web UI: http://localhost:8529 (root / arangopw)

## Repository Layout

```
.
├── DESIGN.md                  # Scope, goals, success criteria
├── pyproject.toml             # uv-managed Python project
├── src/
│   ├── db.py                  # ArangoDB connection helper
│   ├── load.py                # Builds the movies knowledge graph
│   └── aql_examples.py        # Day 1: hand-written AQL queries
├── eval/
│   └── questions.json         # 10 evaluation questions (used all 4 days)
├── notebooks/                 # Jupyter exploration notebooks
├── dashboard/                 # Day 4: Streamlit comparison dashboard
├── data/                      # Optional: raw datasets
└── tests/                     # Tiny smoke tests
```

## Dataset

A hand-crafted **movie knowledge graph**:
- **Movies** (title, description, year, genre, rating)
- **People** (name, bio, role)
- **ACTED_IN** edges
- **DIRECTED** edges

Small enough to debug in the UI, rich enough to demonstrate every retriever pattern.

## Status

- [x] Day 0 — Setup
- [ ] Day 1 — AQL fluency + eval question set
- [ ] Day 2 — Basic Vector Retriever
- [ ] Day 3 — Graph-Enhanced Vector Retriever
- [ ] Day 4 — AQL Templates Retriever + comparison

## License

MIT
