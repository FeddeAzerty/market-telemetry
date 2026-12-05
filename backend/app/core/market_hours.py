from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

EXCHANGE_TZ = ZoneInfo("America/New_York")
REGULAR_OPEN = time(9, 30)
REGULAR_CLOSE = time(16, 0)
EARLY_CLOSE = time(13, 0)

NYSE_HOLIDAYS = frozenset(
    date.fromisoformat(d)
    for d in (
        "2026-01-01",
        "2026-01-19",
        "2026-02-16",
        "2026-04-03",
        "2026-05-25",
        "2026-06-19",
        "2026-07-03",
        "2026-09-07",
        "2026-11-26",
        "2026-12-25",
        "2027-01-01",
        "2027-01-18",
        "2027-02-15",
        "2027-03-26",
        "2027-05-31",
        "2027-06-18",
        "2027-07-05",
        "2027-09-06",
        "2027-11-25",
        "2027-12-24",
        "2028-01-17",
        "2028-02-21",
        "2028-04-14",
        "2028-05-29",
        "2028-06-19",
        "2028-07-04",
        "2028-09-04",
        "2028-11-23",
        "2028-12-25",
    )
)

NYSE_EARLY_CLOSES = frozenset(
    date.fromisoformat(d) for d in ("2026-11-27", "2026-12-24", "2027-11-26", "2028-07-03", "2028-11-24")
)

CALENDAR_YEARS = frozenset(d.year for d in NYSE_HOLIDAYS)


def to_exchange_time(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        raise ValueError("moment must be timezone-aware")
    return moment.astimezone(EXCHANGE_TZ)


def is_trading_day(day: date) -> bool:
    return day.weekday() < 5 and day not in NYSE_HOLIDAYS


def session_close(day: date) -> time:
    return EARLY_CLOSE if day in NYSE_EARLY_CLOSES else REGULAR_CLOSE


def is_market_open(moment: datetime) -> bool:
    local = to_exchange_time(moment)
    day = local.date()
    if not is_trading_day(day):
        return False
    return REGULAR_OPEN <= local.time() < session_close(day)


def session_bounds(day: date) -> tuple[datetime, datetime]:
    opens = datetime.combine(day, REGULAR_OPEN, tzinfo=EXCHANGE_TZ)
    closes = datetime.combine(day, session_close(day), tzinfo=EXCHANGE_TZ)
    return opens, closes


def latest_trading_day(moment: datetime) -> date:
    local = to_exchange_time(moment)
    day = local.date()
    if is_trading_day(day) and local.time() >= REGULAR_OPEN:
        return day
    day -= timedelta(days=1)
    while not is_trading_day(day):
        day -= timedelta(days=1)
    return day


def previous_trading_day(day: date) -> date:
    return latest_trading_day(datetime.combine(day, time.min, tzinfo=EXCHANGE_TZ))


def last_completed_session(moment: datetime) -> date:
    day = latest_trading_day(moment)
    _, closes = session_bounds(day)
    return day if moment >= closes else previous_trading_day(day)


def latest_session_open(moment: datetime) -> datetime:
    opens, _ = session_bounds(latest_trading_day(moment))
    return opens


def calendar_covers(year: int) -> bool:
    return year in CALENDAR_YEARS
