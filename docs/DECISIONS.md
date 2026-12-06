# Implementation decisions

Ollama supplies both chat and multilingual-input embeddings over its HTTP API. The default embedding model is 384-dimensional. Changing dimensions requires a schema migration and reindex. Model calls incur zero provider fees, while infrastructure still has costs.

The mixed route executes SQL first so the document agent can search with the first result. Review geography requires supporting evidence. Similarity alone cannot establish a relationship.

The API key identifies a single workspace. Rotate it only after accounting for the corresponding conversation ownership. Verified drafts are streamed after the critic so users never see a rejected draft.

The first database installation uses an initialization script. Database initialization and seed operations require a distinct administrator connection. Production migration management and managed-cloud infrastructure are separate from this local testing distribution.
