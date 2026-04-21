from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    paper_data_source: str = "arxiv"
    openalex_base_url: str = "https://api.openalex.org"
    openalex_mailto: str | None = None
    openalex_timeout_seconds: float = 20.0
    openalex_per_page: int = 15
    arxiv_base_url: str = "https://export.arxiv.org/api"
    arxiv_per_page: int = 15
    arxiv_title_query_limit: int = 8
    arxiv_title_search_min_results: int = 6
    semantic_model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    semantic_model_enabled: bool = False
    persistent_cache_enabled: bool = True
    persistent_cache_dir: Path | None = None
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://0.0.0.0:5173",
        ]
    )
    cors_origin_regex: str = r"^https?://(localhost|127\.0\.0\.1|0\.0\.0\.0|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3})(:\d+)?$"
    cache_ttl_seconds: int = 60 * 30
    graph_max_edges: int = 72
    graph_max_degree: int = 4
    graph_seed_max_degree: int = 8

    retry_max_attempts: int = 3
    retry_backoff_base: float = 1.0
    retry_backoff_max: float = 10.0

    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_cooldown_seconds: float = 30.0

    database_path: Path | None = None

    model_config = SettingsConfigDict(env_file=".env", env_prefix="SCHOLAR_")

    def model_post_init(self, __context) -> None:
        if self.persistent_cache_dir is None:
            self.persistent_cache_dir = self.project_root / ".cache" / "api-cache"
        if self.database_path is None:
            self.database_path = self.project_root / ".data" / "scholar.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
