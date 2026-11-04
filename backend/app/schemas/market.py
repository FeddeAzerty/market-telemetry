from datetime import datetime

from pydantic import Field

from app.schemas.common import ApiModel, ChartRange, Number


class QuoteOut(ApiModel):
    price: Number
    change: Number | None
    change_pct: Number | None
    open: Number | None
    high: Number | None
    low: Number | None
    prev_close: Number | None
    as_of: datetime
    is_stale: bool = Field(description="True when the quote is not from the latest trading session")


class MarketSummary(ApiModel):
    symbol: str
    name: str
    is_proxy: bool
    proxy_label: str | None
    quote: QuoteOut | None
    market_open: bool
    last_full_refresh: datetime | None


class ChartPoint(ApiModel):
    ts: datetime
    close: Number


class Chart(ApiModel):
    symbol: str
    range: ChartRange
    interval: str
    points: list[ChartPoint]
    baseline: Number | None = Field(
        description="Reference price for the range: previous close for 1D, first close otherwise"
    )
    change: Number | None
    change_pct: Number | None


class Mover(ApiModel):
    symbol: str
    name: str
    sector: str | None
    price: Number
    change: Number | None
    change_pct: Number


class Movers(ApiModel):
    as_of: datetime | None
    gainers: list[Mover]
    losers: list[Mover]
