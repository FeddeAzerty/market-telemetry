from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.services.http.client import ProviderHttpClient
from app.services.providers.base import (
    NotEntitled,
    ProviderError,
    QuoteData,
    SymbolNotFound,
)

BASE_URL = "https://finnhub.io/api/v1"


def to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def check_body(body: Any) -> None:
    if not isinstance(body, dict):
        raise ProviderError("finnhub: unexpected payload")
    if "error" in body:
        message = str(body["error"])
        if "subscription" in message.lower() or "access" in message.lower():
            raise NotEntitled(f"finnhub: {message}")
        raise ProviderError(f"finnhub: {message}")


class FinnhubProvider:
    name = "finnhub"

    def __init__(self, http: ProviderHttpClient) -> None:
        self.http = http

    def get_quote(self, symbol: str) -> QuoteData:
        body = self.http.get_json("/quote", {"symbol": symbol}, check=check_body)
        if not body.get("t") or not body.get("c"):
            raise SymbolNotFound(f"finnhub: no quote data for {symbol}")

        return QuoteData(
            symbol=symbol,
            price=Decimal(str(body["c"])),
            change=to_decimal(body.get("d")),
            change_pct=to_decimal(body.get("dp")),
            open=to_decimal(body.get("o")),
            high=to_decimal(body.get("h")),
            low=to_decimal(body.get("l")),
            prev_close=to_decimal(body.get("pc")),
            as_of=datetime.fromtimestamp(body["t"], tz=UTC),
        )
