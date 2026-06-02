# Design — GraphRAG on ArangoDB Starter Kit

## Goal
Reproducibly implement three foundational GraphRAG retrievers (Basic Vector, Graph-Enhanced Vector, AQL Templates) on ArangoDB, evaluated on a shared set of questions over a small movie knowledge graph.

## Deliverable
- Public GitHub repo with one-command setup
- Three retriever implementations in src/
- Comparison report (markdown + Streamlit dashboard)
- Short blog post summarising findings

## Success Criteria
- `uv run python src/load.py` builds the graph from a clean ArangoDB
- All three retrievers run against the same 10 evaluation questions
- Per-question results saved as JSON
- Comparison dashboard renders locally
- Manager / mentor can reproduce results on their machine

## Out of Scope (v1)
- Distributed ArangoDB
- LangChain / LlamaIndex integration
- Production-grade evaluation (RAGAS, etc.) — manual yes/no scoring for v1
- Web UI for end users
- Multi-tenant or auth concerns
- Datasets larger than ~100 documents

## Hardware
- MacBook (Apple Silicon), 16GB RAM
- Docker Desktop, single-node ArangoDB 3.12

## Stack
| Layer | Choice |
|-------|--------|
| Database | ArangoDB 3.12 (Docker) |
| Query language | AQL |
| Python pkg manager | uv |
| Embeddings | sentence-transformers all-MiniLM-L6-v2 (local, free) |
| LLM (Day 3/4) | Anthropic Claude (deferred — start without) |
| Dashboard | Streamlit |
| Charts | Plotly |

## Daily Insight Targets
At the end of each day, capture **one specific insight** to share with mentor:
- Day 1: An AQL idiom that surprised you
- Day 2: A question where vector search failed and why
- Day 3: A class of questions graph traversal fixed
- Day 4: When AQL templates beat the other two

## Anti-goals (things I will resist)
- Adding more retrievers before all three are working
- Picking a bigger dataset before v1 ships
- Refactoring before the comparison runs end-to-end
- Building abstractions for "future retrievers"
