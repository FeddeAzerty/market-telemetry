from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.models import BarInterval, BarSource, Instrument
from app.routers.deps import get_now
from app.services.ingestion.history import daily_ts, upsert_bars
from app.services.ingestion.profiles import upsert_profile
from app.services.ingestion.quotes import upsert_quote
from app.services.ingestion.seed import Constituent, seed_instruments
from app.services.providers.base import BarData, ProfileData, QuoteData
from tests.helpers import png_bytes

MARKET_OPEN_NOW = datetime(2026, 11, 4, 15, 0, tzinfo=UTC)
TODAY_QUOTE = datetime(2026, 11, 4, 14, 55, tzinfo=UTC)
YESTERDAY_QUOTE = datetime(2026, 11, 3, 20, 59, tzinfo=UTC)

COMPANIES = [
    Constituent("AAA", "Alpha Energy", "Energy", "Oil"),
    Constituent("BBB", "Bravo Power", "Utilities", "Electric"),
    Constituent("CCC", "Charlie Oil", "Energy", "Oil"),
    Constituent("DDD", "Delta Chips", "Information Technology", "Semiconductors"),
]


def make_quote(price: str, change_pct: str, as_of: datetime) -> QuoteData:
    p, pct = Decimal(price), Decimal(change_pct)
    prev = (p / (1 + pct / 100)).quantize(Decimal("0.0001"))
    return QuoteData(
        symbol="",
        price=p,
        change=p - prev,
        change_pct=pct,
        open=prev,
        high=p,
        low=prev,
        prev_close=prev,
        as_of=as_of,
    )


def flat_bar(ts: datetime, close: str) -> BarData:
    c = Decimal(close)
    return BarData(ts=ts, open=c, high=c, low=c, close=c, volume=None)


@pytest.fixture
def market(db: Session) -> dict[str, int]:
    seed_instruments(db, COMPANIES)
    ids = {i.symbol: i.id for i in db.scalars(select(Instrument))}

    upsert_quote(db, ids["SPY"], make_quote("700", "0.5", TODAY_QUOTE), "test")
    upsert_quote(db, ids["AAA"], make_quote("105", "5", TODAY_QUOTE), "test")
    upsert_quote(db, ids["BBB"], make_quote("97", "-3", TODAY_QUOTE), "test")
    upsert_quote(db, ids["CCC"], make_quote("50.5", "1", TODAY_QUOTE), "test")
    upsert_quote(db, ids["DDD"], make_quote("120", "20", YESTERDAY_QUOTE), "test")

    session_start = datetime(2026, 11, 4, 14, 30, tzinfo=UTC)
    spy_bars = [flat_bar(session_start + timedelta(minutes=5 * i), str(697 + i)) for i in range(5)]
    upsert_bars(db, ids["SPY"], BarInterval.INTRADAY, spy_bars, BarSource.PROVIDER)
    upsert_bars(
        db,
        ids["SPY"],
        BarInterval.INTRADAY,
        [flat_bar(datetime(2026, 11, 3, 15, 0, tzinfo=UTC), "690")],
        BarSource.PROVIDER,
    )
    aaa_snapshots = [flat_bar(session_start + timedelta(minutes=10 * i), str(101 + i)) for i in range(3)]
    upsert_bars(db, ids["AAA"], BarInterval.INTRADAY, aaa_snapshots, BarSource.SNAPSHOT)
    db.commit()
    return ids


@pytest.fixture
def aaa_history(db: Session, market: dict[str, int]) -> None:
    first_day = date(2025, 10, 1)
    daily = [
        flat_bar(daily_ts(first_day + timedelta(days=i)), str(80 + i * Decimal("0.05"))) for i in range(399)
    ]
    upsert_bars(db, market["AAA"], BarInterval.DAILY, daily, BarSource.PROVIDER)
    db.commit()


@pytest.fixture
def at_time(db: Session) -> Iterator[Callable[[datetime], TestClient]]:
    clients: list[TestClient] = []

    def make(now: datetime) -> TestClient:
        app = create_app()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_now] = lambda: now
        client = TestClient(app)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()


@pytest.fixture
def api(at_time: Callable[[datetime], TestClient], market: dict[str, int]) -> TestClient:
    return at_time(MARKET_OPEN_NOW)


LOGO_PNG_SIZE = (16, 16)


@pytest.fixture
def logo_png() -> bytes:
    return png_bytes(LOGO_PNG_SIZE)


@pytest.fixture
def profiles(db: Session, market: dict[str, int], logo_png: bytes) -> None:
    caps = {"AAA": ("3000000000", True), "BBB": ("1000000000", False), "CCC": ("2000000000", True)}
    caps["DDD"] = ("5000000000", False)
    for symbol, (cap, has_logo) in caps.items():
        data = ProfileData(
            symbol=symbol,
            market_cap=Decimal(cap),
            website=f"https://{symbol.lower()}.example/",
            industry="Energy",
            logo_url="https://logos.example/logo.png" if has_logo else None,
        )
        upsert_profile(db, market[symbol], data, MARKET_OPEN_NOW, logo=logo_png if has_logo else None)
    db.commit()


SPY_HISTORY_START = date(2025, 10, 1)


def spy_close_on(day: date) -> Decimal:
    return Decimal(600 + (day - SPY_HISTORY_START).days)


@pytest.fixture
def spy_history(db: Session, market: dict[str, int]) -> None:
    daily = [
        flat_bar(
            daily_ts(SPY_HISTORY_START + timedelta(days=i)),
            str(spy_close_on(SPY_HISTORY_START + timedelta(days=i))),
        )
        for i in range(399)
    ]
    upsert_bars(db, market["SPY"], BarInterval.DAILY, daily, BarSource.PROVIDER)
    db.commit()
