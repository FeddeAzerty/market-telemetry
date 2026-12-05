from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


def sqlalchemy_url(url: str) -> str:
    for scheme in ("postgres://", "postgresql://"):
        if url.startswith(scheme):
            return "postgresql+psycopg2://" + url.removeprefix(scheme)
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    postgres_user: str = "market"
    postgres_password: str = "changeme"
    postgres_db: str = "market_telemetry"
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_test_db: str = "market_telemetry_test"
    database_url_override: str = Field("", validation_alias="DATABASE_URL")

    quote_provider: str = "finnhub"
    history_provider: str = "twelvedata"
    profile_provider: str = "finnhub"
    finnhub_api_key: str = ""
    twelvedata_api_key: str = ""
    twelvedata_daily_credits: int = 800

    enable_scheduler: bool = True
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:8080"]
    log_level: str = "INFO"

    constituents_csv: Path = BACKEND_DIR / "data" / "sp500_constituents.csv"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    def _url(self, database: str) -> str:
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{database}"
        )

    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return sqlalchemy_url(self.database_url_override)
        return self._url(self.postgres_db)

    @property
    def test_database_url(self) -> str:
        return self._url(self.postgres_test_db)


@lru_cache
def get_settings() -> Settings:
    return Settings()
