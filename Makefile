.PHONY: help up down load aql embed eval compare logs blog shell verify clean

help:
	@echo "Common targets:"
	@echo ""
	@echo "  Database lifecycle"
	@echo "    make up         - start ArangoDB container"
	@echo "    make down       - stop ArangoDB container"
	@echo "    make shell      - open arangosh inside the container"
	@echo ""
	@echo "  Project pipeline"
	@echo "    make load       - load the movie knowledge graph"
	@echo "    make embed      - generate embeddings on movies + people"
	@echo "    make aql        - run the 5 Day-1 AQL examples"
	@echo ""
	@echo "  Evaluation + reporting"
	@echo "    make eval       - run all 3 retrievers (basic, graph, template)"
	@echo "    make compare    - regenerate the 3-way comparison report"
	@echo "    make blog       - regenerate blog artifacts (chart, html, q4 deep dive)"
	@echo "    make logs       - capture clean terminal logs into logs/"
	@echo ""
	@echo "  Verify"
	@echo "    make verify     - check Docker + ArangoDB + Python pkgs"

up:
	docker start arango >/dev/null 2>&1 || \
	  docker run -d --name arango -e ARANGO_ROOT_PASSWORD=arangopw -p 8529:8529 arangodb:3.12
	@echo "ArangoDB at http://localhost:8529 (root / arangopw)"

down:
	docker stop arango

load:
	uv run python -m src.load

embed:
	uv run python -m src.embed

aql:
	uv run python -m src.aql_examples

eval:
	uv run python -m src.run_eval all

compare:
	uv run python -m src.compare

blog:
	uv run python -m src.build_comparison_doc
	uv run python -m src.build_chart
	uv run python -m src.build_html
	uv run python -m src.build_q4_deepdive

logs:
	@mkdir -p logs
	@echo "Capturing logs into logs/..."
	@$(MAKE) -s verify > logs/01_verify.log 2>&1 || true
	@uv run python -m src.aql_examples > logs/02_aql_examples.log 2>&1
	@uv run python -m src.run_eval basic    > logs/03_eval_basic.log    2>&1
	@uv run python -m src.run_eval graph    > logs/04_eval_graph.log    2>&1
	@uv run python -m src.run_eval template > logs/05_eval_template.log 2>&1
	@uv run python -m src.compare           > logs/06_comparison.log    2>&1
	@echo "Captured 6 logs in logs/"
	@ls -la logs/

shell:
	docker exec -it arango arangosh --server.password arangopw

verify:
	@echo "Docker:"     && docker ps --filter name=arango --format "  {{.Names}} {{.Status}}"
	@echo "ArangoDB:"   && curl -s -u root:arangopw http://localhost:8529/_api/version | head -c 120 && echo ""
	@echo "Python pkgs:" && uv run python -c "from arango import ArangoClient; from sentence_transformers import SentenceTransformer; print('  ok')"
