from datetime import datetime

from app.core.market_hours import latest_trading_day, session_bounds
from app.models import Quote
from app.schemas.market import QuoteOut


def stale_cutoff(now: datetime) -> datetime:
    opens, _ = session_bounds(latest_trading_day(now))
    return opens


def quote_out(quote: Quote | None, now: datetime) -> QuoteOut | None:
    if quote is None:
        return None
    return QuoteOut(
        price=quote.price,
        change=quote.change,
        change_pct=quote.change_pct,
        open=quote.open,
        high=quote.high,
        low=quote.low,
        prev_close=quote.prev_close,
        as_of=quote.as_of,
        is_stale=quote.as_of < stale_cutoff(now),
    )
