import os
from urllib.parse import quote
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    api_key: str
    database_url: str
    readonly_database_url: str
    ollama_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:1.5b"
    embedding_model: str = "all-minilm"
    embedding_backend: str = "ollama"
    sentence_model: str = "BAAI/bge-small-en-v1.5"
    chunk_words: int = 100
    chunk_overlap: int = 15
    requests_per_minute: int = 240
    max_steps: int = 8
    max_tokens: int = 20000
    max_cost_usd: float = 1
    request_timeout_s: int = 120
    use_mcp: bool = False
    mcp_url: str = "http://mcp:8001/mcp"


@lru_cache
def settings() -> Settings:
    if host := os.getenv("DB_HOST"):
        return Settings(
            database_url=f"postgresql+asyncpg://app_rw:{quote(os.environ['APP_PASSWORD'], safe='')}@{host}/insight",
            readonly_database_url=f"postgresql+asyncpg://app_ro:{quote(os.environ['READER_PASSWORD'], safe='')}@{host}/insight",
        )
    return Settings()
