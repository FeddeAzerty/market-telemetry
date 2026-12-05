import hashlib
import math
import random
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import lru_cache

from app.core.market_hours import (
    EXCHANGE_TZ,
    is_trading_day,
    latest_trading_day,
    session_bounds,
)
from app.models.enums import BarInterval
from app.services.providers.base import BarData, ProfileData, ProviderError, QuoteData, SymbolNotFound

NAME = "demo"
EPOCH = date(2025, 1, 2)
BENCHMARK = "SPY"
STEP = timedelta(minutes=5)
CENTS = Decimal("0.01")
PCT = Decimal("0.0001")


@dataclass(frozen=True)
class Traits:
    base: float
    beta: float
    vol: float
    drift: float
    shares: float


@dataclass(frozen=True)
class Session:
    day: date
    open: float
    close: float
    prev_close: float
    nodes: tuple[float, ...]


def rng(*parts: object) -> random.Random:
    digest = hashlib.blake2b(":".join(map(str, parts)).encode(), digest_size=8).digest()
    return random.Random(int.from_bytes(digest, "big"))


def cents(value: float) -> Decimal:
    return Decimal(str(value)).quantize(CENTS)


@lru_cache(maxsize=8)
def calendar(end: date) -> tuple[date, ...]:
    days: list[date] = []
    day = EPOCH
    while day <= end:
        if is_trading_day(day):
            days.append(day)
        day += timedelta(days=1)
    return tuple(days)


@lru_cache(maxsize=64)
def factor(key: str, end: date, sigma: float, drift: float) -> tuple[float, ...]:
    draws = rng("factor", key)
    return tuple(drift + draws.gauss(0, sigma) for _ in calendar(end))


@lru_cache(maxsize=1024)
def traits(symbol: str) -> Traits:
    if symbol == BENCHMARK:
        return Traits(base=590.0, beta=1.0, vol=0.0, drift=0.0, shares=0.0)
    draws = rng("traits", symbol)
    base = math.exp(draws.uniform(math.log(25), math.log(450)))
    beta = draws.uniform(0.7, 1.4)
    vol = draws.uniform(0.008, 0.018)
    drift = draws.gauss(0, 0.0003)
    if draws.random() < 0.025:
        cap = draws.uniform(1e12, 4.5e12)
    else:
        cap = min(max(math.exp(draws.gauss(math.log(3.5e10), 1.0)), 6e9), 9e11)
    return Traits(base, beta, vol, drift, cap / base)


def daily_path(symbol: str, sector: str | None, end: date) -> tuple[tuple[float, ...], tuple[float, ...]]:
    t = traits(symbol)
    market = factor("market", end, 0.009, 0.0004)
    sector_moves = factor(f"sector:{sector}", end, 0.007, 0.0) if sector else None
    draws = rng("daily", symbol)
    log_price = math.log(t.base)
    opens: list[float] = []
    closes: list[float] = []
    for i in range(len(market)):
        gap = draws.gauss(0, max(t.vol, 0.006) * 0.3)
        noise = draws.gauss(0, t.vol)
        jump = draws.gauss(0, 0.05)
        jumped = draws.random() < 0.01 and symbol != BENCHMARK
        move = t.beta * market[i] + t.drift + noise + (sector_moves[i] if sector_moves else 0.0)
        move += jump if jumped else 0.0
        opens.append(math.exp(log_price + gap))
        log_price += move
        closes.append(math.exp(log_price))
    return tuple(opens), tuple(closes)


def intraday_nodes(symbol: str, day: date, open_: float, close: float, vol: float) -> tuple[float, ...]:
    start, end = session_bounds(day)
    steps = int((end - start) / STEP)
    draws = rng("intraday", symbol, day.isoformat())
    walk = [0.0]
    for _ in range(steps):
        walk.append(walk[-1] + draws.gauss(0, 1 / math.sqrt(steps)))
    low, high = math.log(open_), math.log(close)
    sigma = max(vol, 0.006) * 0.8
    return tuple(
        math.exp(low + k / steps * (high - low) + sigma * (walk[k] - k / steps * walk[-1]))
        for k in range(steps + 1)
    )


def previous_trading_day(day: date) -> date:
    return latest_trading_day(datetime.combine(day, time.min, tzinfo=EXCHANGE_TZ))


def last_completed_day(now: datetime) -> date:
    day = latest_trading_day(now)
    _, closes = session_bounds(day)
    return day if now >= closes else previous_trading_day(day)


class DemoMarket:
    name = NAME

    def __init__(
        self,
        sectors: Mapping[str, str | None],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.sectors = {BENCHMARK: None, **{s.upper(): sector for s, sector in sectors.items()}}
        self.clock = clock

    def _sector(self, symbol: str) -> str | None:
        if symbol not in self.sectors:
            raise SymbolNotFound(f"demo: unknown symbol {symbol}")
        return self.sectors[symbol]

    def _sessions(self, symbol: str, end: date, count: int) -> list[Session]:
        if end < EPOCH:
            raise ProviderError(f"demo: no data before {EPOCH}")
        opens, closes = daily_path(symbol, self._sector(symbol), end)
        days = calendar(end)
        vol = traits(symbol).vol
        sessions = []
        for i in range(max(len(days) - count, 0), len(days)):
            prev_close = closes[i - 1] if i else opens[i]
            nodes = intraday_nodes(symbol, days[i], opens[i], closes[i], vol)
            sessions.append(Session(days[i], opens[i], closes[i], prev_close, nodes))
        return sessions

    def get_quote(self, symbol: str) -> QuoteData:
        now = self.clock()
        day = latest_trading_day(now)
        session = self._sessions(symbol, day, 1)[0]
        start, end = session_bounds(day)
        if now < end:
            minutes = int((now - start).total_seconds() // 60)
            k, offset = divmod(minutes, 5)
            a, b = session.nodes[k], session.nodes[k + 1]
            price = a * (b / a) ** (offset / 5)
            seen = [*session.nodes[: k + 1], price]
            as_of = start + timedelta(minutes=minutes)
        else:
            price, seen, as_of = session.close, list(session.nodes), end

        last = cents(price)
        prev_close = cents(session.prev_close)
        change = last - prev_close
        return QuoteData(
            symbol=symbol,
            price=last,
            change=change,
            change_pct=(change / prev_close * 100).quantize(PCT),
            open=cents(session.open),
            high=cents(max(seen)),
            low=cents(min(seen)),
            prev_close=prev_close,
            as_of=as_of.astimezone(UTC),
        )

    def get_bars(self, symbol: str, interval: BarInterval, outputsize: int) -> list[BarData]:
        now = self.clock()
        if interval is BarInterval.DAILY:
            sessions = self._sessions(symbol, last_completed_day(now), outputsize)
            return [self._daily_bar(symbol, s) for s in sessions]

        day = latest_trading_day(now)
        session = self._sessions(symbol, day, 1)[0]
        start, _ = session_bounds(day)
        draws = rng("volume", symbol, day.isoformat())
        bars = []
        for k in range(len(session.nodes) - 1):
            begins = start + k * STEP
            if begins + STEP > now:
                break
            a, b = session.nodes[k], session.nodes[k + 1]
            bars.append(
                BarData(
                    ts=begins.astimezone(UTC),
                    open=cents(a),
                    high=cents(max(a, b)),
                    low=cents(min(a, b)),
                    close=cents(b),
                    volume=int(draws.uniform(2e5, 9e5)),
                )
            )
        return bars[-outputsize:] if outputsize > 0 else []

    def _daily_bar(self, symbol: str, session: Session) -> BarData:
        draws = rng("volume", symbol, session.day.isoformat())
        return BarData(
            ts=datetime.combine(session.day, time.min, tzinfo=UTC),
            open=cents(session.open),
            high=cents(max(session.nodes)),
            low=cents(min(session.nodes)),
            close=cents(session.close),
            volume=int(draws.uniform(1e6, 3e7)),
        )

    def get_profile(self, symbol: str) -> ProfileData:
        self._sector(symbol)
        day = last_completed_day(self.clock())
        _, closes = daily_path(symbol, self.sectors[symbol], day)
        shares = traits(symbol).shares
        return ProfileData(
            symbol=symbol,
            market_cap=cents(shares * closes[-1]) if shares else None,
            website=None,
            industry=None,
            logo_url=None,
        )
