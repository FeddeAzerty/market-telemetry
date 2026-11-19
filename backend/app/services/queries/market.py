from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.market_hours import is_market_open
from app.models import CompanyProfile, FetchRun, FetchStatus, Instrument, Quote
from app.schemas.market import (
    Heatmap,
    HeatmapSector,
    HeatmapTile,
    MarketBreadth,
    MarketSummary,
    Mover,
    Movers,
)
from app.services.queries.freshness import quote_out, stale_cutoff

PROXY_LABEL = "SPY ETF (tracks the S&P 500)"
PCT_PLACES = Decimal("0.0001")
FULL_REFRESH_JOBS = ("quote_sweep", "closing_sweep", "initial_sync", "manual_quotes")


def find_benchmark(session: Session) -> tuple[Instrument, Quote | None] | None:
    row = session.execute(
        select(Instrument, Quote)
        .outerjoin(Quote, Quote.instrument_id == Instrument.id)
        .where(Instrument.is_benchmark.is_(True))
    ).first()
    return (row[0], row[1]) if row else None


def last_full_refresh(session: Session) -> datetime | None:
    return session.scalar(
        select(func.max(FetchRun.finished_at)).where(
            FetchRun.job_name.in_(FULL_REFRESH_JOBS),
            FetchRun.status.in_([FetchStatus.OK, FetchStatus.PARTIAL]),
        )
    )


def market_summary(
    session: Session, instrument: Instrument, quote: Quote | None, now: datetime
) -> MarketSummary:
    return MarketSummary(
        symbol=instrument.symbol,
        name=instrument.name,
        is_proxy=True,
        proxy_label=PROXY_LABEL,
        quote=quote_out(quote, now),
        market_open=is_market_open(now),
        last_full_refresh=last_full_refresh(session),
    )


def _fresh_members(now: datetime):
    return (
        select(Instrument, Quote, CompanyProfile.logo_etag.is_not(None), CompanyProfile.market_cap)
        .join(Quote, Quote.instrument_id == Instrument.id)
        .outerjoin(CompanyProfile, CompanyProfile.instrument_id == Instrument.id)
        .where(
            Instrument.is_sp500_member.is_(True),
            Quote.change_pct.is_not(None),
            Quote.as_of >= stale_cutoff(now),
        )
    )


def top_movers(session: Session, now: datetime, limit: int) -> Movers:
    base = _fresh_members(now)
    gainers = session.execute(
        base.where(Quote.change_pct > 0).order_by(Quote.change_pct.desc(), Instrument.symbol).limit(limit)
    ).all()
    losers = session.execute(
        base.where(Quote.change_pct < 0).order_by(Quote.change_pct.asc(), Instrument.symbol).limit(limit)
    ).all()

    def to_mover(instrument: Instrument, quote: Quote, has_logo: bool | None, _: Decimal | None) -> Mover:
        return Mover(
            symbol=instrument.symbol,
            name=instrument.name,
            sector=instrument.sector,
            price=quote.price,
            change=quote.change,
            change_pct=quote.change_pct,
            has_logo=bool(has_logo),
        )

    rows = [*gainers, *losers]
    return Movers(
        as_of=max((row[1].as_of for row in rows), default=None),
        gainers=[to_mover(*row) for row in gainers],
        losers=[to_mover(*row) for row in losers],
    )


def market_breadth(session: Session, now: datetime) -> MarketBreadth:
    advancers, decliners, unchanged, as_of = session.execute(
        select(
            func.count().filter(Quote.change_pct > 0),
            func.count().filter(Quote.change_pct < 0),
            func.count().filter(Quote.change_pct == 0),
            func.max(Quote.as_of),
        )
        .join(Instrument, Instrument.id == Quote.instrument_id)
        .where(
            Instrument.is_sp500_member.is_(True),
            Quote.change_pct.is_not(None),
            Quote.as_of >= stale_cutoff(now),
        )
    ).one()
    return MarketBreadth(advancers=advancers, decliners=decliners, unchanged=unchanged, as_of=as_of)


def heatmap(session: Session, now: datetime) -> Heatmap:
    rows = session.execute(
        _fresh_members(now).where(CompanyProfile.market_cap > 0, Instrument.sector.is_not(None))
    ).all()
    by_sector: dict[str, list[HeatmapTile]] = defaultdict(list)
    for instrument, quote, _, market_cap in rows:
        by_sector[instrument.sector].append(
            HeatmapTile(
                symbol=instrument.symbol,
                name=instrument.name,
                price=quote.price,
                change_pct=quote.change_pct,
                market_cap=market_cap,
            )
        )

    sectors = []
    for sector, tiles in by_sector.items():
        total = sum((tile.market_cap for tile in tiles), Decimal(0))
        weighted = sum((tile.market_cap * tile.change_pct for tile in tiles), Decimal(0)) / total
        tiles.sort(key=lambda tile: (-tile.market_cap, tile.symbol))
        sectors.append(
            HeatmapSector(
                sector=sector,
                market_cap=total,
                change_pct=weighted.quantize(PCT_PLACES),
                companies=tiles,
            )
        )
    sectors.sort(key=lambda sector: (-sector.market_cap, sector.sector))
    return Heatmap(as_of=max((row[1].as_of for row in rows), default=None), sectors=sectors)
