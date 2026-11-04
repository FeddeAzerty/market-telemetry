from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.market_hours import is_market_open
from app.models import FetchRun, FetchStatus, Instrument, Quote
from app.schemas.market import MarketSummary, Mover, Movers
from app.services.queries.freshness import quote_out, stale_cutoff

PROXY_LABEL = "SPY ETF (tracks the S&P 500)"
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


def top_movers(session: Session, now: datetime, limit: int) -> Movers:
    base = (
        select(Instrument, Quote)
        .join(Quote, Quote.instrument_id == Instrument.id)
        .where(
            Instrument.is_sp500_member.is_(True),
            Quote.change_pct.is_not(None),
            Quote.as_of >= stale_cutoff(now),
        )
    )
    gainers = session.execute(
        base.where(Quote.change_pct > 0).order_by(Quote.change_pct.desc(), Instrument.symbol).limit(limit)
    ).all()
    losers = session.execute(
        base.where(Quote.change_pct < 0).order_by(Quote.change_pct.asc(), Instrument.symbol).limit(limit)
    ).all()

    def to_mover(instrument: Instrument, quote: Quote) -> Mover:
        return Mover(
            symbol=instrument.symbol,
            name=instrument.name,
            sector=instrument.sector,
            price=quote.price,
            change=quote.change,
            change_pct=quote.change_pct,
        )

    rows = [*gainers, *losers]
    return Movers(
        as_of=max((quote.as_of for _, quote in rows), default=None),
        gainers=[to_mover(*row) for row in gainers],
        losers=[to_mover(*row) for row in losers],
    )
