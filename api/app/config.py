"""Application configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "postgresql+asyncpg://chronoforge:chronoforge@localhost:5432/chronoforge"

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None

    # Temporal
    temporal_address: str = "localhost:7233"
    temporal_namespace: str = "default"

    # LakeFS
    lakefs_endpoint: str = "http://localhost:8000"
    lakefs_access_key: str = "AKIAIOSFOLQUICKSTART"
    lakefs_secret_key: str = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"

    # TEI (Embeddings)
    tei_url: str = "http://localhost:8081"

    # CORS
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # Git cache
    git_cache_dir: str = "/git-cache"

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
