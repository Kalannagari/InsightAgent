# InsightAgent

Ask questions about Brazilian e-commerce data and uploaded reports. InsightAgent runs Qwen through Ollama, searches documents with PostgreSQL and pgvector, and executes validated reporting queries through a separate read-only connection. Each answer has an expandable trace and clickable evidence.

![A live question and its cited result in the analyst workspace](docs/demo.gif)

## How a question becomes an answer

The planner chooses SQL, document search, both tools or a direct response. For a question about the slowest state and its customer reviews, PostgreSQL calculates the state first. Document search then retrieves comments from that state. The workspace shows the result with separate citations for the calculation and the passages. [Architecture diagrams and full project flow](docs/architecture.md)

## Run locally

Install Docker Desktop with Linux containers (or Docker Engine with Compose), Python 3.11+ and Git. Start Docker, then run these commands from the repository root.

```sh
python scripts/setup.py
docker compose up --build -d
python -m pip install httpx
python scripts/seed.py
python scripts/ingest_documents.py
```

Setup generates a unique workspace API key and three database passwords in the ignored .env file. Open **http://localhost:8788** and paste the value of API_KEY into **Workspace API key**. Try “How many orders are in the orders table?” and open **Query 1** to inspect the SQL and rows. Use **Documents** to upload a PDF or UTF-8 text file, then ask a question about it. A new chat starts a separate conversation.

The first start downloads the database image and Ollama model weights. Check startup with `docker compose ps -a` and `docker compose logs models api`. The models helper exits after both downloads finish. Stop with `docker compose down`. Data and weights persist in Docker volumes. Docker ports bind to loopback. Keep the API key out of commits and screenshots.

## Data and model settings

The seed command downloads and transactionally replaces the nine Olist shop tables. Review ingestion indexes a small, state-labelled sample. Put owner-approved public reports in data/documents and rerun ingestion to add them. File hashes prevent duplicate ingestion. Choose the chat model in .env with LLM_MODEL. The default is qwen2.5:1.5b. The API and MCP share the same private Ollama server. Set USE_MCP=true and rerun Compose to exercise the remote transport.

## Test

```sh
python -m pip install -r requirements.txt pytest pytest-asyncio ruff mypy
python -m pytest -q
ruff check .
mypy eval/metrics.py backend/app/retrieval/loaders.py
docker compose exec -T api python -m scripts.smoke
docker compose exec -T api python -m scripts.retrieval_smoke
cd frontend
npm ci
npm run build
```

Run the two smoke commands after seeding. They use the running database, MCP server and Ollama runtime and add labelled synthetic test documents. The regression threshold in .env.example applies only to the synthetic CI corpus. The GitHub Actions job executes these checks against an isolated database.

## API and evaluations

The API listens at http://localhost:8787 and requires X-API-Key. GET /health and GET /ready check process and dependency status. POST /chat accepts question and optional conversation_id. Send Accept: text/event-stream for step, token, final and error events. POST /ingest accepts multipart file and strategy. GET /documents lists indexed files. GET /conversations/{id} returns history. GET and DELETE /preferences manage remembered preferences.

Review the JSONL files under eval/datasets, provide ground truth and change status to verified after review. Run `python scripts/evaluate.py retrieval`, `python scripts/evaluate.py answer`, or `python scripts/evaluate.py agent`. Pass a JSON configuration as an optional second argument. Retrieval supports hybrid, rewrite, filters and an optional reranker. The cross-encoder requires sentence-transformers installed in the API image. The agent runner supports mode single or multi. Run `python eval/report.py` to regenerate the result table. Runs with no verified items produce no quality scores.

[Evaluation report](docs/eval_report.md) · [Architecture](docs/architecture.md) · [Model card](docs/model_card.md) · [Data card](docs/data_card.md) · [Implementation decisions](docs/DECISIONS.md)

## Operations

For Langfuse, set TRACE_DB_PASSWORD, TRACE_SESSION_SECRET and TRACE_SALT locally, then run `docker compose -f docker-compose.yml -f infra/langfuse/compose.yml up -d`. Open http://localhost:8790 to create a project. Set LANGFUSE_HOST=http://langfuse:3000 and the two project keys in .env, then recreate the API service. Each completed question emits a trace with the HTTP request ID and one span per agent step.

The AWS directory includes CDK infrastructure, deployment and teardown scripts. Deployment requires an AWS testing account, its credentials, a certificate, and a DNS name. [AWS instructions](infra/aws/README.md)
