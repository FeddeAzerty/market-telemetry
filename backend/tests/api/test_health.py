from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Instrument
from app.services.ingestion.quotes import upsert_quote
from app.services.ingestion.seed import Constituent, seed_instruments
from tests.helpers import quote


def test_health_reports_database_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "demo_data": False, "jobs": {}}


def test_openapi_docs_available(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").json()["info"]["title"] == "Market Telemetry API"


def test_health_says_when_prices_are_simulated(client: TestClient, db: Session) -> None:
    seed_instruments(db, [Constituent("AAA", "AAA Inc", "Energy", "Oil")])
    instrument_id = db.scalar(select(Instrument.id).where(Instrument.symbol == "AAA"))
    upsert_quote(db, instrument_id, quote("AAA"), "demo")
    db.commit()

    assert client.get("/api/v1/health").json()["demo_data"] is True
