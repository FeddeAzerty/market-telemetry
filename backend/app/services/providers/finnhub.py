from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.services.http.client import ProviderHttpClient
from app.services.providers.base import (
    NotEntitled,
    ProfileData,
    ProviderError,
    QuoteData,
    SymbolNotFound,
)

BASE_URL = "https://finnhub.io/api/v1"
MILLION = Decimal(1_000_000)
CENTS = Decimal("0.01")


def to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def text_or_none(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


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

    def get_profile(self, symbol: str) -> ProfileData:
        body = self.http.get_json("/stock/profile2", {"symbol": symbol}, check=check_body)
        if not body:
            raise SymbolNotFound(f"finnhub: no profile for {symbol}")

        market_cap = to_decimal(body.get("marketCapitalization"))
        return ProfileData(
            symbol=symbol,
            market_cap=(market_cap * MILLION).quantize(CENTS) if market_cap else None,
            website=text_or_none(body.get("weburl")),
            industry=text_or_none(body.get("finnhubIndustry")),
            logo_url=text_or_none(body.get("logo")),
        )
