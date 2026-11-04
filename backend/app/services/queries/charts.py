from datetime import datetime, timedelta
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


def build_chart(
    session: Session, instrument: Instrument, quote: Quote | None, range_: ChartRange, now: datetime
) -> Chart:
    if range_ == "1D":
        points, baseline, interval = _intraday(session, instrument, quote, now)
    else:
        points, baseline, interval = _daily(session, instrument, quote, now, RANGE_LOOKBACK[range_])

    change = change_pct = None
    if points and baseline:
        change = points[-1].close - baseline
        change_pct = (change / baseline * 100).quantize(PCT_PLACES)
    return Chart(
        symbol=instrument.symbol,
        range=range_,
        interval=interval,
        points=points,
        baseline=baseline,
        change=change,
        change_pct=change_pct,
    )
