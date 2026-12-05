from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from statistics import correlation, mean

import pytest

from app.core.market_hours import EXCHANGE_TZ
from app.models.enums import BarInterval
from app.services.providers.base import SymbolNotFound
from app.services.providers.demo import DemoMarket

ENERGY = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
UTILITIES = ["UUA", "UUB", "UUC", "UUD", "UUE", "UUF"]
SECTORS = {**{s: "Energy" for s in ENERGY}, **{s: "Utilities" for s in UTILITIES}}

DURING = datetime(2026, 12, 3, 11, 7, 30, tzinfo=EXCHANGE_TZ)
AFTER = datetime(2026, 12, 3, 18, 0, tzinfo=EXCHANGE_TZ)
SATURDAY = datetime(2026, 12, 5, 12, 0, tzinfo=EXCHANGE_TZ)
EARLY_CLOSE = datetime(2026, 11, 27, 14, 0, tzinfo=EXCHANGE_TZ)


def market(now: datetime) -> DemoMarket:
    return DemoMarket(SECTORS, clock=lambda: now.astimezone(UTC))


def test_prices_are_repeatable() -> None:
    assert market(DURING).get_quote("AAA") == market(DURING).get_quote("AAA")
    assert market(DURING).get_bars("AAA", BarInterval.DAILY, 30) == market(DURING).get_bars(
        "AAA", BarInterval.DAILY, 30
    )


def test_quote_moves_during_the_session_and_stays_inside_the_days_range() -> None:
    now = market(DURING).get_quote("AAA")
    later = market(DURING + timedelta(minutes=90)).get_quote("AAA")

    assert now.as_of == datetime(2026, 12, 3, 11, 7, tzinfo=EXCHANGE_TZ)
    assert now.low <= now.price <= now.high
    assert later.price != now.price
    assert (later.open, later.prev_close) == (now.open, now.prev_close)
    assert now.change == now.price - now.prev_close
    assert now.change_pct == (now.change / now.prev_close * 100).quantize(Decimal("0.0001"))


def test_previous_close_is_yesterdays_daily_bar() -> None:
    quote = market(DURING).get_quote("AAA")
    yesterday = market(DURING).get_bars("AAA", BarInterval.DAILY, 1)[0]

    assert yesterday.ts == datetime(2026, 12, 2, tzinfo=UTC)
    assert quote.prev_close == yesterday.close


def test_quote_after_the_close_matches_the_days_bar() -> None:
    quote = market(AFTER).get_quote("AAA")
    today = market(AFTER).get_bars("AAA", BarInterval.DAILY, 1)[0]

    assert quote.as_of == datetime(2026, 12, 3, 16, 0, tzinfo=EXCHANGE_TZ)
    assert today.ts == datetime(2026, 12, 3, tzinfo=UTC)
    assert (today.open, today.high, today.low, today.close) == (
        quote.open,
        quote.high,
        quote.low,
        quote.price,
    )


def test_weekend_quote_is_fridays_close() -> None:
    friday_evening = datetime(2026, 12, 4, 17, 0, tzinfo=EXCHANGE_TZ)

    assert market(SATURDAY).get_quote("AAA") == market(friday_evening).get_quote("AAA")


def test_daily_bars_are_trading_days_only() -> None:
    bars = market(DURING).get_bars("AAA", BarInterval.DAILY, 10)
    days = [bar.ts.date() for bar in bars]

    assert len(days) == 10
    assert days == sorted(days)
    assert days[-1] == date(2026, 12, 2)
    assert date(2026, 11, 26) not in days
    assert all(day.weekday() < 5 for day in days)
    assert all(bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high for bar in bars)


def test_intraday_bars_cover_the_session_so_far() -> None:
    times = [
        bar.ts.astimezone(EXCHANGE_TZ) for bar in market(DURING).get_bars("SPY", BarInterval.INTRADAY, 80)
    ]

    assert times[0] == datetime(2026, 12, 3, 9, 30, tzinfo=EXCHANGE_TZ)
    assert times[-1] == datetime(2026, 12, 3, 11, 0, tzinfo=EXCHANGE_TZ)
    assert all(b - a == timedelta(minutes=5) for a, b in zip(times, times[1:], strict=False))


def test_intraday_bars_follow_regular_and_early_closes() -> None:
    full_day = market(AFTER).get_bars("SPY", BarInterval.INTRADAY, 80)
    early_day = market(EARLY_CLOSE).get_bars("SPY", BarInterval.INTRADAY, 80)

    assert len(full_day) == 78
    assert full_day[-1].close == market(AFTER).get_quote("SPY").price
    assert len(early_day) == 42
    assert early_day[-1].ts.astimezone(EXCHANGE_TZ).time().isoformat() == "12:55:00"


def test_companies_in_the_same_sector_move_together() -> None:
    def returns(symbol: str) -> list[float]:
        closes = [float(bar.close) for bar in market(AFTER).get_bars(symbol, BarInterval.DAILY, 250)]
        return [b / a - 1 for a, b in zip(closes, closes[1:], strict=False)]

    moves = {symbol: returns(symbol) for symbol in SECTORS}
    same = mean(correlation(moves[a], moves[b]) for a in ENERGY for b in ENERGY if a < b)
    across = mean(correlation(moves[a], moves[b]) for a in ENERGY for b in UTILITIES)

    assert same - across > 0.1
    assert across > 0


def test_profile_has_a_market_cap_that_follows_the_price_and_no_logo() -> None:
    today = market(AFTER).get_profile("AAA")
    next_day = market(AFTER + timedelta(days=1)).get_profile("AAA")
    closes = [bar.close for bar in market(AFTER + timedelta(days=1)).get_bars("AAA", BarInterval.DAILY, 2)]

    assert today.market_cap and today.market_cap > 0
    assert today.logo_url is None
    assert float(next_day.market_cap / today.market_cap) == pytest.approx(
        float(closes[1] / closes[0]), rel=1e-3
    )


def test_unknown_symbols_are_not_found_but_the_benchmark_is() -> None:
    with pytest.raises(SymbolNotFound):
        market(DURING).get_quote("ZZZZ")
    assert market(DURING).get_quote("SPY").price > 0
