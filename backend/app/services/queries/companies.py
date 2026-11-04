from datetime import datetime

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.models import Instrument, Quote
from app.schemas.company import CompanyDetail, CompanyPage, CompanyRow, SortField, SortOrder
from app.services.queries.freshness import quote_out, stale_cutoff

SORT_COLUMNS = {
    "symbol": Instrument.symbol,
    "name": Instrument.name,
    "sector": Instrument.sector,
    "price": Quote.price,
    "change_pct": Quote.change_pct,
}


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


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
    stmt = (
        select(Instrument, Quote)
        .outerjoin(Quote, Quote.instrument_id == Instrument.id)
        .where(Instrument.is_sp500_member.is_(True))
    )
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
            as_of=quote.as_of if quote else None,
            is_stale=quote is None or quote.as_of < cutoff,
        )
        for instrument, quote in rows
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


def find_company(session: Session, symbol: str) -> tuple[Instrument, Quote | None] | None:
    row = session.execute(
        select(Instrument, Quote)
        .outerjoin(Quote, Quote.instrument_id == Instrument.id)
        .where(Instrument.symbol == symbol, Instrument.is_sp500_member.is_(True))
    ).first()
    return (row[0], row[1]) if row else None


def company_detail(instrument: Instrument, quote: Quote | None, now: datetime) -> CompanyDetail:
    return CompanyDetail(
        symbol=instrument.symbol,
        name=instrument.name,
        sector=instrument.sector,
        sub_industry=instrument.sub_industry,
        quote=quote_out(quote, now),
    )
