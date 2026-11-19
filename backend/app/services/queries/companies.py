from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import NamedTuple

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.core.market_hours import latest_trading_day
from app.models import BarInterval, CompanyProfile, Instrument, PriceBar, Quote
from app.schemas.company import (
    CompanyDetail,
    CompanyPage,
    CompanyRow,
    Period,
    PeriodChange,
    PriceRange,
    SortField,
    SortOrder,
)
from app.services.queries.freshness import quote_out, stale_cutoff

PCT_PLACES = Decimal("0.0001")
YEAR = timedelta(days=365)
PERIOD_LOOKBACK: dict[Period, timedelta] = {"1W": timedelta(days=7), "1M": timedelta(days=30), "1Y": YEAR}

SORT_COLUMNS = {
    "symbol": Instrument.symbol,
    "name": Instrument.name,
    "sector": Instrument.sector,
    "price": Quote.price,
    "change_pct": Quote.change_pct,
    "market_cap": CompanyProfile.market_cap,
}


class CompanyRecord(NamedTuple):
    instrument: Instrument
    quote: Quote | None
    profile: CompanyProfile | None


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _company_select():
    return (
        select(Instrument, Quote, CompanyProfile)
        .outerjoin(Quote, Quote.instrument_id == Instrument.id)
        .outerjoin(CompanyProfile, CompanyProfile.instrument_id == Instrument.id)
        .where(Instrument.is_sp500_member.is_(True))
    )


def list_companies(
    session: Session,
    now: datetime,
    search: str | None = None,
    sector: str | None = None,
    sort: SortField = "symbol",
    order: SortOrder = "asc",
    page: int = 1,
    page_size: int = 50,
) -> CompanyPage:
    stmt = _company_select()
    ordering = []
    if search:
        term = search.strip()
        pattern = f"%{_escape_like(term)}%"
        stmt = stmt.where(
            or_(Instrument.symbol.ilike(pattern, escape="\\"), Instrument.name.ilike(pattern, escape="\\"))
        )
        ordering.append(case((Instrument.symbol == term.upper(), 0), else_=1))
    if sector:
        stmt = stmt.where(Instrument.sector == sector)

    total = session.scalar(select(func.count()).select_from(stmt.subquery()))

    column = SORT_COLUMNS[sort]
    ordering.append(column.asc().nulls_last() if order == "asc" else column.desc().nulls_last())
    ordering.append(Instrument.symbol)
    rows = session.execute(stmt.order_by(*ordering).offset((page - 1) * page_size).limit(page_size))

    cutoff = stale_cutoff(now)
    items = [
        CompanyRow(
            symbol=instrument.symbol,
            name=instrument.name,
            sector=instrument.sector,
            price=quote.price if quote else None,
            change_pct=quote.change_pct if quote else None,
            market_cap=profile.market_cap if profile else None,
            as_of=quote.as_of if quote else None,
            is_stale=quote is None or quote.as_of < cutoff,
            has_logo=bool(profile and profile.logo_etag),
        )
        for instrument, quote, profile in rows
    ]
    return CompanyPage(items=items, total=total or 0, page=page, page_size=page_size)


def list_sectors(session: Session) -> list[str]:
    return list(
        session.scalars(
            select(Instrument.sector)
            .where(Instrument.is_sp500_member.is_(True), Instrument.sector.is_not(None))
            .distinct()
            .order_by(Instrument.sector)
        )
    )


def find_company(session: Session, symbol: str) -> CompanyRecord | None:
    row = session.execute(_company_select().where(Instrument.symbol == symbol)).first()
    return CompanyRecord(*row) if row else None


def find_logo(session: Session, symbol: str) -> tuple[bytes, str] | None:
    row = session.execute(
        select(CompanyProfile.logo, CompanyProfile.logo_etag)
        .join(Instrument, Instrument.id == CompanyProfile.instrument_id)
        .where(
            Instrument.symbol == symbol,
            Instrument.is_sp500_member.is_(True),
            CompanyProfile.logo.is_not(None),
        )
    ).first()
    return (row[0], row[1]) if row else None


def _close_on_or_before(session: Session, instrument_id: int, day: date) -> Decimal | None:
    return session.scalar(
        select(PriceBar.close)
        .where(
            PriceBar.instrument_id == instrument_id,
            PriceBar.interval == BarInterval.DAILY,
            PriceBar.ts <= datetime.combine(day, time.min, tzinfo=UTC),
        )
        .order_by(PriceBar.ts.desc())
        .limit(1)
    )


def _latest_close(session: Session, instrument_id: int) -> Decimal | None:
    return session.scalar(
        select(PriceBar.close)
        .where(PriceBar.instrument_id == instrument_id, PriceBar.interval == BarInterval.DAILY)
        .order_by(PriceBar.ts.desc())
        .limit(1)
    )


def _performance(
    session: Session, instrument_id: int, current: Decimal | None, now: datetime
) -> list[PeriodChange]:
    trading_day = latest_trading_day(now)
    reference_days: dict[Period, date] = {
        "1W": trading_day - PERIOD_LOOKBACK["1W"],
        "1M": trading_day - PERIOD_LOOKBACK["1M"],
        "YTD": date(trading_day.year - 1, 12, 31),
        "1Y": trading_day - PERIOD_LOOKBACK["1Y"],
    }
    changes = []
    for period, day in reference_days.items():
        reference = _close_on_or_before(session, instrument_id, day)
        change = None
        if current is not None and reference:
            change = ((current / reference - 1) * 100).quantize(PCT_PLACES)
        changes.append(PeriodChange(period=period, change_pct=change))
    return changes


def _range_52w(session: Session, instrument_id: int, quote: Quote | None, now: datetime) -> PriceRange | None:
    low, high = session.execute(
        select(func.min(PriceBar.low), func.max(PriceBar.high)).where(
            PriceBar.instrument_id == instrument_id,
            PriceBar.interval == BarInterval.DAILY,
            PriceBar.ts >= now - YEAR,
        )
    ).one()
    if quote is not None and quote.as_of >= stale_cutoff(now):
        lows = [value for value in (low, quote.low, quote.price) if value is not None]
        highs = [value for value in (high, quote.high, quote.price) if value is not None]
        low, high = min(lows), max(highs)
    if low is None or high is None:
        return None
    return PriceRange(low=low, high=high)


def company_detail(session: Session, record: CompanyRecord, now: datetime) -> CompanyDetail:
    instrument, quote, profile = record
    current = quote.price if quote is not None else _latest_close(session, instrument.id)
    return CompanyDetail(
        symbol=instrument.symbol,
        name=instrument.name,
        sector=instrument.sector,
        sub_industry=instrument.sub_industry,
        market_cap=profile.market_cap if profile else None,
        website=profile.website if profile else None,
        has_logo=bool(profile and profile.logo_etag),
        quote=quote_out(quote, now),
        range_52w=_range_52w(session, instrument.id, quote, now),
        performance=_performance(session, instrument.id, current, now),
    )
