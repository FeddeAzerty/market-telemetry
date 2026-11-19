from bisect import bisect_right
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.market_hours import latest_trading_day, session_bounds, to_exchange_time
from app.models import BarInterval, BarSource, Instrument, PriceBar, Quote
from app.schemas.common import ChartRange
from app.schemas.market import Chart, ChartPoint
from app.services.queries.freshness import stale_cutoff

RANGE_LOOKBACK = {"1M": timedelta(days=31), "1Y": timedelta(days=366)}
PCT_PLACES = Decimal("0.0001")


def _bars(
    session: Session,
    instrument_id: int,
    interval: BarInterval,
    start: datetime,
    end: datetime | None = None,
    source: BarSource | None = None,
) -> list[ChartPoint]:
    stmt = select(PriceBar.ts, PriceBar.close).where(
        PriceBar.instrument_id == instrument_id,
        PriceBar.interval == interval,
        PriceBar.ts >= start,
    )
    if end is not None:
        stmt = stmt.where(PriceBar.ts <= end)
    if source is not None:
        stmt = stmt.where(PriceBar.source == source)
    return [ChartPoint(ts=ts, close=close) for ts, close in session.execute(stmt.order_by(PriceBar.ts))]


def _intraday(
    session: Session, instrument: Instrument, quote: Quote | None, now: datetime
) -> tuple[list[ChartPoint], Decimal | None, str]:
    opens, closes = session_bounds(latest_trading_day(now))
    source = BarSource.PROVIDER if instrument.is_benchmark else BarSource.SNAPSHOT
    points = _bars(session, instrument.id, BarInterval.INTRADAY, opens, closes, source)

    baseline = None
    if quote is not None and quote.as_of >= opens:
        baseline = quote.prev_close
        if quote.as_of <= closes and (not points or quote.as_of > points[-1].ts):
            points.append(ChartPoint(ts=quote.as_of, close=quote.price))
    interval = "5min" if instrument.is_benchmark else "sampled"
    return points, baseline, interval


def _daily(
    session: Session, instrument: Instrument, quote: Quote | None, now: datetime, lookback: timedelta
) -> tuple[list[ChartPoint], Decimal | None, str]:
    points = _bars(session, instrument.id, BarInterval.DAILY, now - lookback)
    if quote is not None and quote.as_of >= stale_cutoff(now):
        quote_day = to_exchange_time(quote.as_of).date()
        if not points or points[-1].ts.date() < quote_day:
            points.append(ChartPoint(ts=quote.as_of, close=quote.price))
    baseline = points[0].close if points else None
    return points, baseline, "1day"


def _trading_date(ts: datetime) -> date:
    utc = ts.astimezone(UTC)
    return utc.date() if utc.time() == time.min else to_exchange_time(ts).date()


def align_benchmark(
    points: list[ChartPoint], benchmark: list[ChartPoint], intraday: bool
) -> list[Decimal | None]:
    def key(point: ChartPoint) -> datetime | date:
        return point.ts if intraday else _trading_date(point.ts)

    keys = [key(point) for point in benchmark]
    aligned = []
    for point in points:
        index = bisect_right(keys, key(point)) - 1
        aligned.append(benchmark[index].close if index >= 0 else None)
    return aligned


def _points(
    session: Session, instrument: Instrument, quote: Quote | None, range_: ChartRange, now: datetime
) -> tuple[list[ChartPoint], Decimal | None, str]:
    if range_ == "1D":
        return _intraday(session, instrument, quote, now)
    return _daily(session, instrument, quote, now, RANGE_LOOKBACK[range_])


def build_chart(
    session: Session,
    instrument: Instrument,
    quote: Quote | None,
    range_: ChartRange,
    now: datetime,
    benchmark: tuple[Instrument, Quote | None] | None = None,
) -> Chart:
    points, baseline, interval = _points(session, instrument, quote, range_, now)

    change = change_pct = None
    if points and baseline:
        change = points[-1].close - baseline
        change_pct = (change / baseline * 100).quantize(PCT_PLACES)

    aligned = None
    if benchmark is not None:
        benchmark_points, _, _ = _points(session, *benchmark, range_, now)
        aligned = align_benchmark(points, benchmark_points, intraday=range_ == "1D")

    return Chart(
        symbol=instrument.symbol,
        range=range_,
        interval=interval,
        points=points,
        baseline=baseline,
        change=change,
        change_pct=change_pct,
        benchmark_symbol=benchmark[0].symbol if benchmark else None,
        benchmark=aligned,
    )
