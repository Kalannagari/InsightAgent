# Model card

The Compose runtime pulls Qwen2.5 1.5B and all-minilm from Ollama. The chat model plans, proposes SQL, drafts prose and reviews claims. The embedding model produces 384-dimensional vectors. Ollama runs on the private service network. No hosted model key is required.

A small model can choose the wrong route, generate invalid SQL, miss Portuguese-language evidence or abstain on questions the collection could answer. Review citations before using results. Replacing the chat model requires updating LLM_MODEL and restarting Compose. Changing the embedding model requires rebuilding the index.

The optional cross-encoder uses a separate CPU model installation. Model weights carry their upstream licenses.
