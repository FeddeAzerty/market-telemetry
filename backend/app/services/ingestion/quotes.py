from collections.abc import Sequence
from datetime import datetime
from typing import NamedTuple

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import BarInterval, BarSource, Instrument, PriceBar, Quote
from app.services.ingestion.runs import RunStats, SessionFactory, StopCheck, never_stop, track_run
from app.services.providers.base import AuthError, ProviderError, QuoteData, QuoteProvider

COMMIT_EVERY = 25


class Target(NamedTuple):
    instrument_id: int
    symbol: str
    is_benchmark: bool


def select_targets(
    session: Session,
    symbols: Sequence[str] | None = None,
    missing_only: bool = False,
    benchmark_only: bool = False,
    stale_before: datetime | None = None,
) -> list[Target]:
    stmt = (
        select(Instrument.id, Instrument.symbol, Instrument.is_benchmark)
        .outerjoin(Quote, Quote.instrument_id == Instrument.id)
        .where(or_(Instrument.is_sp500_member.is_(True), Instrument.is_benchmark.is_(True)))
        .order_by(
            Instrument.is_benchmark.desc(),
            Quote.fetched_at.asc().nulls_first(),
            Instrument.symbol,
        )
    )
    if symbols:
        stmt = stmt.where(Instrument.symbol.in_(symbols))
    if stale_before is not None:
        stmt = stmt.where(or_(Quote.instrument_id.is_(None), Quote.as_of < stale_before))
    elif missing_only:
        stmt = stmt.where(Quote.instrument_id.is_(None))
    if benchmark_only:
        stmt = stmt.where(Instrument.is_benchmark.is_(True))
    return [Target(*row) for row in session.execute(stmt)]


def upsert_quote(session: Session, instrument_id: int, data: QuoteData, provider: str) -> None:
    values = {
        "price": data.price,
        "change": data.change,
        "change_pct": data.change_pct,
        "open": data.open,
        "high": data.high,
        "low": data.low,
        "prev_close": data.prev_close,
        "as_of": data.as_of,
        "provider": provider,
    }
    stmt = insert(Quote).values(instrument_id=instrument_id, **values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Quote.instrument_id],
        set_={**values, "fetched_at": func.now()},
    )
    session.execute(stmt)


def save_snapshot(session: Session, instrument_id: int, data: QuoteData) -> None:
    stmt = insert(PriceBar).values(
        instrument_id=instrument_id,
        interval=BarInterval.INTRADAY,
        ts=data.as_of,
        open=data.price,
        high=data.price,
        low=data.price,
        close=data.price,
        source=BarSource.SNAPSHOT,
    )
    session.execute(stmt.on_conflict_do_nothing(constraint="uq_price_bars_instrument_interval_ts"))


def refresh_quotes(
    session_factory: SessionFactory,
    provider: QuoteProvider,
    job_name: str = "quote_sweep",
    symbols: Sequence[str] | None = None,
    missing_only: bool = False,
    benchmark_only: bool = False,
    snapshots: bool = True,
    should_stop: StopCheck = never_stop,
    stale_before: datetime | None = None,
) -> RunStats:
    with session_factory() as session:
        targets = select_targets(session, symbols, missing_only, benchmark_only, stale_before)

    with track_run(session_factory, job_name) as stats, session_factory() as session:
        for count, target in enumerate(targets, start=1):
            if should_stop():
                break
            try:
                data = provider.get_quote(target.symbol)
            except AuthError:
                raise
            except ProviderError as exc:
                stats.failure(target.symbol, exc)
                continue

            upsert_quote(session, target.instrument_id, data, provider.name)
            if snapshots and not target.is_benchmark:
                save_snapshot(session, target.instrument_id, data)
            stats.success()
            if count % COMMIT_EVERY == 0:
                session.commit()
                stats.checkpoint()
        session.commit()
    return stats
