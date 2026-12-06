# InsightAgent architecture and project flow

Ask **“Which state has the slowest deliveries, and what do customers there complain about?”** InsightAgent answers this in two stages. PostgreSQL calculates the delivery ranking. The winning state then becomes a filter on the review search. An analyst can open the calculation and the original comments independently.

## System architecture

```mermaid
flowchart LR
    User[Analyst] --> Web[React workspace and Nginx]
    Web -->|Chat or upload| API[FastAPI]
    API --> Chat[Chat service]
    Chat --> Graph[LangGraph workflow]
    Graph -->|Plan, generate SQL, draft or review| Qwen[Qwen on Ollama]
    Graph --> Tools[Tool client]
    Tools -->|Default| Handlers[Search, schema and SQL tools]
    Tools -.->|Optional transport| MCP[MCP server]
    MCP --> Handlers
    Handlers -->|Read-only reporting queries| Shop[(PostgreSQL shop schema)]
    Handlers --> Search[Hybrid document retrieval]
    API --> Ingest[Document ingestion]
    Ingest --> Emb[Embedding model on Ollama]
    Search --> Emb
    Ingest --> App[(PostgreSQL app schema and pgvector)]
    Search --> App
    Chat -->|History, checkpoints and results| App
    Chat -.->|Optional trace export| LF[Langfuse]
```

The agents are steps in one workflow. They use the same local chat model for different tasks. The default model is `qwen2.5:1.5b`. A second model, `all-minilm`, turns text into numeric vectors for similarity search. The browser talks to FastAPI through Nginx. Database credentials stay on the server. [Compose services](../docker-compose.yml) · [Model settings](../backend/app/config.py)

## 1. Prepare the two sources of evidence

| Source | How it gets into the system | What the analyst can inspect |
|---|---|---|
| Structured Olist data | The seed script downloads the dataset, loads nine tables into staging, then replaces the reporting tables in the `shop` schema in one transaction. | The SQL statement, returned columns and result rows behind a number. |
| Reports, text and reviews | An upload to `POST /ingest` or the ingestion script supplies a PDF, text file or review CSV. The script also selects up to four non-empty Olist comments per state and labels each with its state. | A passage, its source title and its PDF page or CSV data-row number. |

For an upload, the service hashes the file contents. A repeat upload returns the existing document ID. For a new file, it extracts text and splits it into passages. The default uses 100-word windows with 15 words of overlap. The paragraph-aware strategy starts a new window at each paragraph boundary. The service embeds batches of up to 64 passages and writes the text, location and vector in one transaction. PostgreSQL also indexes the text for keyword search. A failed upload rolls back. [Seed script](../scripts/seed.py) · [Review sampling](../scripts/ingest_documents.py) · [Ingestion service](../backend/app/services/ingest_service.py)

## 2. Follow one question through the system

```mermaid
flowchart TD
    Q[Receive question and load conversation] --> P[Planner]
    P -->|sql or both| S[SQL agent]
    P -->|docs| D[Document agent]
    P -->|direct| A[Synthesizer]
    S -->|sql| A
    S -->|both: use first result row| D
    D --> A
    A --> C[Critic]
    C -->|Revise within limits| A
    C -->|Accepted| F[Resolve citations and save]
    C -->|Unresolved after revisions| U[Return insufficient-evidence answer]
    U --> F
    F --> UI[Stream answer and show evidence]
```

1. **Receive the question.** The browser sends `POST /chat` with the workspace API key, question and optional conversation ID. FastAPI checks the key and validates the question. The chat service loads up to eight recent messages for a follow-up and reads the workspace preferences.
2. **Choose a route.** The planner asks Ollama for a route and search question. A recognized all-time delivery leaderboard uses SQL. Asking for customer comments as well selects both tools. A direct request such as “Remember that I prefer short answers” can save a preference without searching.
3. **Collect SQL evidence.** The SQL agent reads the reporting schema. It uses a reviewed query for the standard delivery leaderboard and asks Ollama to generate SQL for other questions. The validator checks the allowed tables, columns and query form and caps results at 200 rows. A separate read-only database role executes the query. The tool records the attempt and returns a query ID. The agent can make up to three attempts when a query fails.
4. **Collect document evidence.** The search tool embeds the question, ranks up to 20 passages by vector similarity and retrieves up to 20 keyword matches. Reciprocal Rank Fusion combines the ranked lists and the tool returns up to five passages by default. For the mixed delivery question, it first restricts the search to the winning state and the Olist review source. Query rewriting and cross-encoder reranking are optional experiment settings.
5. **Build and check the answer.** A SQL-only answer can render the exact returned rows. A strongly matching document question can quote a passage directly. For the recognized mixed delivery question, the answer combines the measured average with up to three matching review excerpts. Other evidence-backed answers use Ollama to draft cited claims. The critic accepts exact excerpts and the deterministic delivery summary directly. For generated claims it checks citation markers and numbers, then asks Ollama to review support. Unresolved issues allow up to two revisions within the run budget.
6. **Return the evidence.** The service converts numbered draft markers to stable query or passage IDs and saves the question, answer and steps. The browser receives a `step` event when each agent finishes, then answer-text events and a `final` event. **Query** opens the SQL and rows, **Source** opens the passage, and **Show steps** displays the execution trace.

The graph defaults to eight steps, 20,000 model tokens and 120 seconds. If evidence is missing, verification remains unresolved, or the graph reaches a limit, it can return an insufficient-evidence answer. Notes distinguish a verification or budget failure from a search that found nothing. [Chat service](../backend/app/services/chat_service.py) · [Agent workflow](../backend/app/agents/graph.py) · [SQL tool](../backend/app/tools/sql_tool.py) · [Retrieval pipeline](../backend/app/retrieval/pipeline.py)

## 3. Inspect a real result

In the seeded Olist demo, **RR had the longest average delivery time at 29.39 days**. Open the SQL citation to see how the metric is defined. The query joins orders to customers, excludes orders without a delivery timestamp, measures elapsed time from purchase to delivery, and ranks states by their average. This measures elapsed delivery time. A question about *lateness against a promised date* would require a different calculation.

One cited RR review begins *“Chegou bem fora do prazo”* (“It arrived well past the deadline”). Open its source to read the rest. The SQL result establishes the state average. The review illustrates one customer's experience. Estimating how common that complaint is would require analysing a representative collection of reviews. [Delivery query](../backend/app/tools/delivery.sql) · [Data card](data_card.md)

## 4. Follow-ups, monitoring and evaluation

| When | What happens |
|---|---|
| The analyst asks a follow-up | The browser sends the previous conversation ID. The server checks workspace ownership and supplies recent messages to the planner. A new conversation starts fresh. Explicitly saved preferences can carry across conversations. |
| An engineer investigates an answer | The run ID links the saved result to its agent steps and SQL attempts. LangGraph saves per-run checkpoints. When Langfuse is configured, the exported trace includes the HTTP request ID and agent spans. |
| A developer pushes a change | GitHub Actions runs lint, configured type checks, tests, a live Compose smoke test, a synthetic retrieval check and the frontend build. The smoke test exercises real Ollama, PostgreSQL and both tool transports. |
| An evaluator compares quality | The evaluation service runs owner-verified questions and records per-question results and metrics. The report is generated from those result files. The published business evaluation currently has zero verified items. |

To try the flow, open the local workspace, ask the example question, and inspect both citations and **Show steps**. For installation, cloud deployment and evaluation commands, use the linked guides. [Local setup](../README.md#run-locally) · [CI workflow](../.github/workflows/ci.yml) · [Evaluation report](eval_report.md) · [AWS deployment](../infra/aws/README.md)
