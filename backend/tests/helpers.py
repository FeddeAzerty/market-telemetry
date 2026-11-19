import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.services.ingestion.history import daily_ts
from app.services.providers.base import BarData, QuoteData

FIXTURES = Path(__file__).parent / "fixtures"
AS_OF = datetime(2026, 11, 4, 17, 0, tzinfo=UTC)
NOW = datetime(2026, 11, 4, 22, 0, tzinfo=UTC)


def load_fixture(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeQuoteProvider:
    name = "fake"

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[str] = []

    def get_quote(self, symbol: str) -> Any:
        self.calls.append(symbol)
        result = self.responses[symbol]
        if isinstance(result, Exception):
            raise result
        return result


class FakeHistoryProvider:
    name = "fake"

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[tuple[str, Any, int]] = []

    def get_bars(self, symbol: str, interval: Any, outputsize: int) -> Any:
        self.calls.append((symbol, interval, outputsize))
        result = self.responses.get(symbol, [])
        if isinstance(result, Exception):
            raise result
        return result


def quote(symbol: str, price: str = "100", as_of: datetime = AS_OF) -> QuoteData:
    p = Decimal(price)
    return QuoteData(
        symbol=symbol,
        price=p,
        change=Decimal("1"),
        change_pct=Decimal("1.01"),
        open=p - 1,
        high=p + 2,
        low=p - 2,
        prev_close=p - 1,
        as_of=as_of,
    )


def bar(day: date, close: str = "50", volume: int | None = 1000) -> BarData:
    c = Decimal(close)
    return BarData(ts=daily_ts(day), open=c, high=c, low=c, close=c, volume=volume)


class FakeProfileProvider:
    name = "fake"

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[str] = []

    def get_profile(self, symbol: str) -> Any:
        self.calls.append(symbol)
        result = self.responses[symbol]
        if isinstance(result, Exception):
            raise result
        return result


class FakeImages:
    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[str] = []

    def fetch(self, url: str) -> bytes:
        self.calls.append(url)
        result = self.responses[url]
        if isinstance(result, Exception):
            raise result
        return result


def png_bytes(
    size: tuple[int, int] = (512, 512), color: tuple[int, int, int, int] = (30, 58, 138, 255)
) -> bytes:
    from io import BytesIO

    from PIL import Image

    out = BytesIO()
    Image.new("RGBA", size, color).save(out, format="PNG")
    return out.getvalue()
