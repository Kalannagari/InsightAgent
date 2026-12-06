# Implementation decisions



Ollama supplies both chat and multilingual-input embeddings over its HTTP API. The default embedding model is 384-dimensional. Changing dimensions requires a schema migration and reindex. Model calls incur zero provider fees, while infrastructure still has costs.



The mixed route executes SQL first so the document agent can search with the first result. Review geography requires supporting evidence. Similarity alone cannot establish a relationship.



The API key identifies a single workspace. Rotate it only after accounting for the corresponding conversation ownership. Verified drafts are streamed after the critic so users never see a rejected draft.



The first database installation uses an initialization script. Database initialization and seed operations require a distinct administrator connection. Production migration management and managed-cloud infrastructure are separate from this local testing distribution.



Alembic adopts the initial schema at API startup. LangGraph stores per-run checkpoints in the app schema; conversation history is stored separately by user and conversation.



The default backend embeds with Ollama for a small install. For alternate 384-dimensional models and optional cross-encoder tests, build with INSTALL_CROSS_ENCODER=true and select EMBEDDING_BACKEND=sentence-transformers. Run chunk or embedding sweeps against independent fresh databases so each index contains exactly one representation.



The synthetic continuous-integration set has a configurable regression floor. Business quality metrics require separately verified labels. The AWS stack was synthesized locally. Live cloud provisioning, teardown, owner-selected PDFs and human judge agreement require the owner's environment or review.


The standard all-time delivery leaderboard has a reviewed SQL template. Other time slices and metrics use Ollama-generated SQL. For this mixed route, search restricts review evidence to the winning state before quoting customer comments.
