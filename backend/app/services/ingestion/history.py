from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import NamedTuple

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.market_hours import EXCHANGE_TZ, last_completed_session
from app.models import BarInterval, BarSource, Instrument, PriceBar, Quote
from app.services.ingestion.quotes import Target
from app.services.ingestion.runs import RunStats, SessionFactory, StopCheck, never_stop, track_run
from app.services.providers.base import AuthError, BarData, HistoryProvider, ProviderError

DAILY_LOOKBACK = 260
INTRADAY_LOOKBACK = 80
TOP_UP_MARGIN = 5
INTRADAY_RETENTION = timedelta(days=7)


def daily_ts(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def upsert_bars(
    session: Session,
    instrument_id: int,
    interval: BarInterval,
    bars: Sequence[BarData],
    source: BarSource,
) -> int:
    if not bars:
        return 0
    rows = [
        {
            "instrument_id": instrument_id,
            "interval": interval,
            "ts": bar.ts,
            "open": bar.open,
            "high": bar.high,
            "low": bar.low,
            "close": bar.close,
            "volume": bar.volume,
            "source": source,
        }
        for bar in bars
    ]
    stmt = insert(PriceBar).values(rows)
    overwrite_provider_bars = source is BarSource.PROVIDER
    stmt = stmt.on_conflict_do_update(
        constraint="uq_price_bars_instrument_interval_ts",
        set_={col: stmt.excluded[col] for col in ("open", "high", "low", "close", "volume", "source")},
        where=None if overwrite_provider_bars else PriceBar.source != BarSource.PROVIDER,
    )
    session.execute(stmt)
    return len(rows)


def benchmark_target(session: Session) -> Target | None:
    row = session.execute(
        select(Instrument.id, Instrument.symbol, Instrument.is_benchmark).where(
            Instrument.is_benchmark.is_(True)
        )
    ).first()
    return Target(*row) if row else None


def refresh_benchmark_intraday(
    session_factory: SessionFactory, provider: HistoryProvider, outputsize: int = INTRADAY_LOOKBACK
) -> RunStats:
    with session_factory() as session:
        target = benchmark_target(session)
    with track_run(session_factory, "benchmark_intraday") as stats:
        if target is None:
            return stats
        bars = provider.get_bars(target.symbol, BarInterval.INTRADAY, outputsize)
        with session_factory() as session:
            upsert_bars(session, target.instrument_id, BarInterval.INTRADAY, bars, BarSource.PROVIDER)
            session.commit()
        stats.success()
    return stats


class HistoryTarget(NamedTuple):
    instrument_id: int
    symbol: str
    is_benchmark: bool
    latest: datetime | None
    has_history: bool

    def lookback(self, now: datetime, limit: int) -> int:
        if self.latest is None or not self.has_history:
            return limit
        return min(limit, (now.date() - self.latest.date()).days + TOP_UP_MARGIN)


def select_history_targets(
    session: Session, now: datetime, symbols: Sequence[str] | None = None
) -> list[HistoryTarget]:
    daily = (
        select(
            PriceBar.instrument_id,
            func.max(PriceBar.ts).label("latest"),
            func.count().filter(PriceBar.source == BarSource.PROVIDER).label("provider_bars"),
        )
        .where(PriceBar.interval == BarInterval.DAILY)
        .group_by(PriceBar.instrument_id)
        .subquery()
    )
    stmt = (
        select(
            Instrument.id,
            Instrument.symbol,
            Instrument.is_benchmark,
            daily.c.latest,
            func.coalesce(daily.c.provider_bars, 0) > 0,
        )
        .outerjoin(daily, daily.c.instrument_id == Instrument.id)
        .where(
            or_(Instrument.is_sp500_member.is_(True), Instrument.is_benchmark.is_(True)),
            or_(
                daily.c.instrument_id.is_(None),
                daily.c.provider_bars == 0,
                daily.c.latest < daily_ts(last_completed_session(now)),
            ),
        )
        .order_by(Instrument.is_benchmark.desc(), daily.c.latest.asc().nulls_first(), Instrument.symbol)
    )
    if symbols:
        stmt = stmt.where(Instrument.symbol.in_(symbols))
    return [HistoryTarget(*row) for row in session.execute(stmt)]


def backfill_daily(
    session_factory: SessionFactory,
    provider: HistoryProvider,
    max_calls: int,
    now: datetime | None = None,
    symbols: Sequence[str] | None = None,
    outputsize: int = DAILY_LOOKBACK,
    should_stop: StopCheck = never_stop,
) -> RunStats:
    now = now or datetime.now(UTC)
    with session_factory() as session:
        targets = select_history_targets(session, now, symbols)[:max_calls]

    with track_run(session_factory, "daily_backfill") as stats, session_factory() as session:
        for target in targets:
            if should_stop():
                break
            try:
                bars = provider.get_bars(target.symbol, BarInterval.DAILY, target.lookback(now, outputsize))
            except AuthError:
                raise
            except ProviderError as exc:
                stats.failure(target.symbol, exc)
                stats.checkpoint()
                continue
            upsert_bars(session, target.instrument_id, BarInterval.DAILY, bars, BarSource.PROVIDER)
            session.commit()
            stats.success()
            stats.checkpoint()
    return stats


def record_daily_bars(session_factory: SessionFactory, trading_day: date) -> RunStats:
    day_start = datetime.combine(trading_day, time.min, tzinfo=EXCHANGE_TZ)
    day_end = day_start + timedelta(days=1)

    with track_run(session_factory, "daily_bars_from_quotes") as stats, session_factory() as session:
        quotes = session.scalars(
            select(Quote).where(
                Quote.as_of >= day_start,
                Quote.as_of < day_end,
                Quote.open.is_not(None),
                Quote.high.is_not(None),
                Quote.low.is_not(None),
            )
        ).all()
        for quote in quotes:
            bar = BarData(
                ts=daily_ts(trading_day),
                open=quote.open,
                high=quote.high,
                low=quote.low,
                close=quote.price,
                volume=None,
            )
            upsert_bars(session, quote.instrument_id, BarInterval.DAILY, [bar], BarSource.EOD_QUOTE)
            stats.success()
        session.commit()
    return stats


def prune_intraday(
    session_factory: SessionFactory, now: datetime, retention: timedelta = INTRADAY_RETENTION
) -> int:
    with session_factory() as session:
        result = session.execute(
            delete(PriceBar).where(
                PriceBar.interval == BarInterval.INTRADAY,
                PriceBar.ts < now - retention,
            )
        )
        session.commit()
        return result.rowcount
