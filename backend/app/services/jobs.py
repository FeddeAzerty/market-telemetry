import logging
import threading
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.market_hours import is_market_open, latest_session_open, latest_trading_day
from app.models import BarInterval, FetchRun, Instrument, PriceBar
from app.services.ingestion.history import (
    backfill_daily,
    daily_ts,
    prune_intraday,
    record_daily_bars,
    refresh_benchmark_intraday,
)
from app.services.ingestion.profiles import ImageSource, refresh_profiles
from app.services.ingestion.quotes import refresh_quotes
from app.services.ingestion.runs import SessionFactory
from app.services.providers.base import HistoryProvider, ProfileProvider, QuoteProvider

log = logging.getLogger(__name__)

HISTORY_JOBS = ("daily_backfill", "benchmark_intraday")
INTRADAY_RESERVE = 100
INTRADAY_GRACE = timedelta(minutes=10)


def history_calls_today(session: Session, now: datetime) -> int:
    midnight = datetime.combine(now.astimezone(UTC).date(), time.min, tzinfo=UTC)
    used = session.scalar(
        select(func.coalesce(func.sum(FetchRun.symbols_ok + FetchRun.symbols_failed), 0)).where(
            FetchRun.job_name.in_(HISTORY_JOBS),
            FetchRun.started_at >= midnight,
        )
    )
    return int(used or 0)


class MarketJobs:
    def __init__(
        self,
        session_factory: SessionFactory,
        quotes: QuoteProvider,
        history: HistoryProvider,
        daily_credit_limit: int,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        profiles: ProfileProvider | None = None,
        images: ImageSource | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.quotes = quotes
        self.history = history
        self.daily_credit_limit = daily_credit_limit
        self.clock = clock
        self.profiles = profiles
        self.images = images
        self.stop_event = threading.Event()

    def stopping(self) -> bool:
        return self.stop_event.is_set()

    def benchmark_quote(self) -> None:
        if is_market_open(self.clock()):
            refresh_quotes(
                self.session_factory,
                self.quotes,
                job_name="benchmark_quote",
                benchmark_only=True,
                snapshots=False,
            )

    def quote_sweep(self) -> None:
        if is_market_open(self.clock()):
            refresh_quotes(self.session_factory, self.quotes, should_stop=self.stopping)

    def benchmark_bar_since(self, interval: BarInterval, since: datetime) -> bool:
        with self.session_factory() as session:
            found = session.scalar(
                select(PriceBar.id)
                .join(Instrument, Instrument.id == PriceBar.instrument_id)
                .where(
                    Instrument.is_benchmark.is_(True),
                    PriceBar.interval == interval,
                    PriceBar.ts >= since,
                )
                .limit(1)
            )
        return found is not None

    def benchmark_intraday(self) -> None:
        now = self.clock()
        due = is_market_open(now) or is_market_open(now - INTRADAY_GRACE)
        if due or not self.benchmark_bar_since(BarInterval.INTRADAY, latest_session_open(now)):
            refresh_benchmark_intraday(self.session_factory, self.history)

    def session_recorded(self, day: date) -> bool:
        return self.benchmark_bar_since(BarInterval.DAILY, daily_ts(day))

    def close_of_day(self) -> None:
        now = self.clock()
        if is_market_open(now):
            return
        day = latest_trading_day(now)
        if self.session_recorded(day):
            return
        refresh_quotes(
            self.session_factory,
            self.quotes,
            job_name="closing_sweep",
            should_stop=self.stopping,
        )
        record_daily_bars(self.session_factory, day)
        removed = prune_intraday(self.session_factory, now)
        log.info("Pruned %d old intraday bars", removed)

    def history_budget(self) -> int:
        with self.session_factory() as session:
            used = history_calls_today(session, self.clock())
        return max(0, self.daily_credit_limit - INTRADAY_RESERVE - used)

    def daily_backfill(self) -> None:
        budget = self.history_budget()
        if budget == 0:
            log.info("Skipping daily backfill: history budget used up for today")
            return
        backfill_daily(
            self.session_factory,
            self.history,
            max_calls=budget,
            now=self.clock(),
            should_stop=self.stopping,
        )

    def initial_sync(self) -> None:
        now = self.clock()
        if not is_market_open(now) and not self.session_recorded(latest_trading_day(now)):
            self.close_of_day()
        else:
            self.refresh_stale_quotes(now)
        refresh_benchmark_intraday(self.session_factory, self.history)

    def refresh_stale_quotes(self, now: datetime) -> None:
        refresh_quotes(
            self.session_factory,
            self.quotes,
            job_name="initial_sync",
            stale_before=latest_session_open(now),
            should_stop=self.stopping,
        )

    def update_profiles(self) -> None:
        if self.profiles is None or self.images is None:
            return
        refresh_profiles(
            self.session_factory,
            self.profiles,
            self.images,
            now=self.clock(),
            should_stop=self.stopping,
        )

    def run_due(self) -> None:
        self.quote_sweep()
        self.benchmark_intraday()
        self.close_of_day()
        self.daily_backfill()
        self.update_profiles()
