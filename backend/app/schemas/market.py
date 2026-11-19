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
    benchmark_symbol: str | None = None
    benchmark: list[Number | None] | None = Field(
        default=None,
        description="Benchmark closes aligned to each point, when compare=true",
    )


class Mover(ApiModel):
    symbol: str
    name: str
    sector: str | None
    price: Number
    change: Number | None
    change_pct: Number
    has_logo: bool


class Movers(ApiModel):
    as_of: datetime | None
    gainers: list[Mover]
    losers: list[Mover]


class MarketBreadth(ApiModel):
    advancers: int
    decliners: int
    unchanged: int
    as_of: datetime | None


class HeatmapTile(ApiModel):
    symbol: str
    name: str
    price: Number
    change_pct: Number
    market_cap: Number


class HeatmapSector(ApiModel):
    sector: str
    market_cap: Number
    change_pct: Number = Field(description="Market-cap-weighted average change")
    companies: list[HeatmapTile]


class Heatmap(ApiModel):
    as_of: datetime | None
    sectors: list[HeatmapSector]
