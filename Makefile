PYTHON ?= python
up:
	$(PYTHON) scripts/setup.py
	docker compose up --build -d
down:
	docker compose down
seed:
	$(PYTHON) scripts/seed.py
	$(PYTHON) scripts/ingest_documents.py
test:
	$(PYTHON) -m pytest -q
lint:
	ruff check .
typecheck:
	mypy eval/metrics.py backend/app/retrieval/loaders.py
	cd frontend && npm run build
eval-retrieval:
	$(PYTHON) scripts/evaluate.py retrieval
eval-agent:
	$(PYTHON) scripts/evaluate.py agent
report:
	$(PYTHON) eval/report.py
