import pytest

from app.core.config import Settings

PARTS = {
    "postgres_user": "market",
    "postgres_password": "secret",
    "postgres_host": "db",
    "postgres_port": 5432,
    "postgres_db": "market_telemetry",
    "postgres_test_db": "market_telemetry_test",
}


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_hosted_database_url_is_converted_for_sqlalchemy(
    monkeypatch: pytest.MonkeyPatch, scheme: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"{scheme}://user:pw@ep-cool.neon.tech/neondb?sslmode=require")

    settings = Settings(_env_file=None, **PARTS)

    assert settings.database_url == "postgresql+psycopg2://user:pw@ep-cool.neon.tech/neondb?sslmode=require"
    assert settings.test_database_url == "postgresql+psycopg2://market:secret@db:5432/market_telemetry_test"


def test_database_url_is_built_from_parts_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert Settings(_env_file=None, **PARTS).database_url == (
        "postgresql+psycopg2://market:secret@db:5432/market_telemetry"
    )
