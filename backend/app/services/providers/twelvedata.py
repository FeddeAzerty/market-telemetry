from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from app.models.enums import BarInterval
from app.services.http.client import ProviderHttpClient
from app.services.providers.base import (
    AuthError,
    BarData,
    NotEntitled,
    ProviderError,
    RateLimited,
    SymbolNotFound,
)

BASE_URL = "https://api.twelvedata.com"
INTERVALS = {BarInterval.DAILY: "1day", BarInterval.INTRADAY: "5min"}
MAX_OUTPUTSIZE = 5000
DEFAULT_TIMEZONE = "America/New_York"


def check_body(body: Any) -> None:
    if not isinstance(body, dict):
        raise ProviderError("twelvedata: unexpected payload")
    if body.get("status") != "error":
        return
    code = body.get("code")
    message = f"twelvedata: {body.get('message', 'unknown error')}"
    if code == 429:
        raise RateLimited(message, retry_after=60.0)
    if code in (400, 404):
        raise SymbolNotFound(message)
    if code == 401:
        raise AuthError(message)
    if code == 403:
        raise NotEntitled(message)
    raise ProviderError(message)


def parse_bar(row: dict[str, Any], interval: BarInterval, tz: ZoneInfo) -> BarData:
    raw = row["datetime"]
    if interval is BarInterval.DAILY:
        ts = datetime.combine(date.fromisoformat(raw[:10]), time.min, tzinfo=UTC)
    else:
        ts = datetime.fromisoformat(raw).replace(tzinfo=tz).astimezone(UTC)
    volume = row.get("volume")
    return BarData(
        ts=ts,
        open=Decimal(row["open"]),
        high=Decimal(row["high"]),
        low=Decimal(row["low"]),
        close=Decimal(row["close"]),
        volume=int(volume) if volume not in (None, "") else None,
    )


class TwelveDataProvider:
    name = "twelvedata"

    def __init__(self, http: ProviderHttpClient) -> None:
        self.http = http

    def get_bars(self, symbol: str, interval: BarInterval, outputsize: int) -> list[BarData]:
        params = {
            "symbol": symbol,
            "interval": INTERVALS[interval],
            "outputsize": min(max(outputsize, 1), MAX_OUTPUTSIZE),
        }
        body = self.http.get_json("/time_series", params, check=check_body)
        tz = ZoneInfo(body.get("meta", {}).get("exchange_timezone") or DEFAULT_TIMEZONE)
        bars = [parse_bar(row, interval, tz) for row in body.get("values") or []]
        return sorted(bars, key=lambda bar: bar.ts)
