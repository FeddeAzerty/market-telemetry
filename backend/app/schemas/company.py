from datetime import datetime
from typing import Literal

from app.schemas.common import ApiModel, Number
from app.schemas.market import QuoteOut

SortField = Literal["symbol", "name", "sector", "price", "change_pct", "market_cap"]
SortOrder = Literal["asc", "desc"]
Period = Literal["1W", "1M", "YTD", "1Y"]


class CompanyRow(ApiModel):
    symbol: str
    name: str
    sector: str | None
    price: Number | None
    change_pct: Number | None
    market_cap: Number | None
    as_of: datetime | None
    is_stale: bool
    has_logo: bool


class CompanyPage(ApiModel):
    items: list[CompanyRow]
    total: int
    page: int
    page_size: int


class PriceRange(ApiModel):
    low: Number
    high: Number


class PeriodChange(ApiModel):
    period: Period
    change_pct: Number | None


class CompanyDetail(ApiModel):
    symbol: str
    name: str
    sector: str | None
    sub_industry: str | None
    market_cap: Number | None
    website: str | None
    has_logo: bool
    quote: QuoteOut | None
    range_52w: PriceRange | None
    performance: list[PeriodChange]
