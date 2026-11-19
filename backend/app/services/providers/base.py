from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from app.models.enums import BarInterval


class ProviderError(Exception):
    pass


class SymbolNotFound(ProviderError):
    pass


class NotEntitled(ProviderError):
    pass


class AuthError(ProviderError):
    pass


class TransientProviderError(ProviderError):
    pass


class RateLimited(TransientProviderError):
    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


@dataclass(frozen=True)
class QuoteData:
    symbol: str
    price: Decimal
    change: Decimal | None
    change_pct: Decimal | None
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    prev_close: Decimal | None
    as_of: datetime


@dataclass(frozen=True)
class ProfileData:
    symbol: str
    market_cap: Decimal | None
    website: str | None
    industry: str | None
    logo_url: str | None


@dataclass(frozen=True)
class BarData:
    ts: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int | None


class QuoteProvider(Protocol):
    name: str

    def get_quote(self, symbol: str) -> QuoteData: ...


class HistoryProvider(Protocol):
    name: str

    def get_bars(self, symbol: str, interval: BarInterval, outputsize: int) -> list[BarData]: ...


class ProfileProvider(Protocol):
    name: str

    def get_profile(self, symbol: str) -> ProfileData: ...
