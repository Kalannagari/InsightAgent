# Architecture

```mermaid
flowchart LR
  UI[React workspace] --> API[FastAPI]
  API --> Graph[LangGraph workflow]
  Graph --> Ollama
  Graph --> Tools
  Tools --> MCP[Optional MCP transport]
  Tools --> Reader[Read-only shop connection]
  Tools --> Retrieval[Hybrid retrieval]
  Retrieval --> Index[PostgreSQL and pgvector]
  API --> Memory[Conversations, evidence and traces]
  Memory --> Index
```

A planner selects a route. A SQL agent receives the shop catalog and retries failed SELECT statements. Document search uses cosine distance and PostgreSQL full-text ranking, then reciprocal rank fusion. Synthesis assigns short evidence markers, and the critic checks citation presence and numeric consistency. Approved markers resolve to stable evidence IDs in the UI.

Every SQL attempt has an audit row. Completed questions and steps persist together. Server-sent events report completed steps as they happen and deliver verified answer text. The MCP server uses the same tool functions as the API. Compose exposes only the browser and API ports on loopback.
