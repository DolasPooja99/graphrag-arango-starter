.PHONY: help up down load aql shell verify

help:
	@echo "Common targets:"
	@echo "  make up       - start ArangoDB container"
	@echo "  make down     - stop ArangoDB container"
	@echo "  make load     - load the movie knowledge graph"
	@echo "  make aql      - run the 5 Day-1 AQL examples"
	@echo "  make shell    - open arangosh inside the container"
	@echo "  make verify   - check setup is working"

up:
	docker start arango >/dev/null 2>&1 || \
	  docker run -d --name arango -e ARANGO_ROOT_PASSWORD=arangopw -p 8529:8529 arangodb:3.12
	@echo "ArangoDB at http://localhost:8529 (root / arangopw)"

down:
	docker stop arango

load:
	uv run python src/load.py

aql:
	uv run python src/aql_examples.py

shell:
	docker exec -it arango arangosh --server.password arangopw

verify:
	@echo "Docker:"     && docker ps --filter name=arango --format "  {{.Names}} {{.Status}}"
	@echo "ArangoDB:"   && curl -s -u root:arangopw http://localhost:8529/_api/version | head -c 120 && echo ""
	@echo "Python pkgs:" && uv run python -c "from arango import ArangoClient; from sentence_transformers import SentenceTransformer; print('  ok')"
