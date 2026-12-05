from datetime import UTC, date, datetime

import pytest

from app.core.market_hours import (
    EXCHANGE_TZ,
    calendar_covers,
    is_market_open,
    is_trading_day,
    last_completed_session,
    latest_trading_day,
)


def ny(*args: int) -> datetime:
    return datetime(*args, tzinfo=EXCHANGE_TZ)


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (ny(2026, 11, 4, 9, 29), False),
        (ny(2026, 11, 4, 9, 30), True),
        (ny(2026, 11, 4, 15, 59), True),
        (ny(2026, 11, 4, 16, 0), False),
        (ny(2026, 11, 7, 12, 0), False),
        (ny(2026, 11, 26, 12, 0), False),
        (ny(2026, 11, 27, 12, 59), True),
        (ny(2026, 11, 27, 13, 0), False),
        (ny(2026, 7, 3, 12, 0), False),
    ],
    ids=[
        "before-open",
        "open",
        "last-minute",
        "close",
        "saturday",
        "thanksgiving",
        "early-close-before",
        "early-close-after",
        "july-3-observed",
    ],
)
def test_is_market_open(moment: datetime, expected: bool) -> None:
    assert is_market_open(moment) is expected


def test_handles_daylight_saving_in_utc() -> None:
    assert is_market_open(datetime(2026, 7, 1, 13, 30, tzinfo=UTC))
    assert not is_market_open(datetime(2026, 12, 1, 13, 30, tzinfo=UTC))
    assert is_market_open(datetime(2026, 12, 1, 14, 30, tzinfo=UTC))


def test_rejects_naive_datetimes() -> None:
    with pytest.raises(ValueError):
        is_market_open(datetime(2026, 11, 4, 12, 0))


def test_trading_days() -> None:
    assert is_trading_day(date(2026, 11, 4))
    assert not is_trading_day(date(2026, 11, 8))
    assert not is_trading_day(date(2027, 3, 26))


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (ny(2026, 11, 4, 12, 0), date(2026, 11, 4)),
        (ny(2026, 11, 4, 8, 0), date(2026, 11, 3)),
        (ny(2026, 11, 8, 12, 0), date(2026, 11, 6)),
        (ny(2026, 11, 27, 8, 0), date(2026, 11, 25)),
    ],
)
def test_latest_trading_day(moment: datetime, expected: date) -> None:
    assert latest_trading_day(moment) == expected


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (ny(2026, 11, 4, 12, 0), date(2026, 11, 3)),
        (ny(2026, 11, 4, 16, 0), date(2026, 11, 4)),
        (ny(2026, 11, 8, 12, 0), date(2026, 11, 6)),
        (ny(2026, 11, 27, 13, 30), date(2026, 11, 27)),
    ],
    ids=["during-session", "at-close", "weekend", "after-early-close"],
)
def test_last_completed_session(moment: datetime, expected: date) -> None:
    assert last_completed_session(moment) == expected


def test_calendar_covers_current_and_next_year() -> None:
    assert calendar_covers(2026) and calendar_covers(2027)
    assert not calendar_covers(2030)
