from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.market_hours import EXCHANGE_TZ
from app.models import BarInterval, BarSource, FetchRun, FetchStatus, Instrument
from app.services.ingestion.history import upsert_bars
from app.services.ingestion.quotes import refresh_quotes
from app.services.ingestion.runs import SessionFactory
from app.services.ingestion.seed import Constituent, seed_instruments
from app.services.jobs import INTRADAY_RESERVE, MarketJobs
from app.services.providers.base import BarData
from app.services.scheduler import build_scheduler
from tests.helpers import (
    FakeHistoryProvider,
    FakeImages,
    FakeProfileProvider,
    FakeQuoteProvider,
    bar,
    quote,
)

OPEN = datetime(2026, 11, 4, 11, 0, tzinfo=EXCHANGE_TZ)
CLOSED = datetime(2026, 11, 7, 11, 0, tzinfo=EXCHANGE_TZ)
AFTER_CLOSE = datetime(2026, 11, 4, 16, 5, tzinfo=EXCHANGE_TZ)
EARLY_CLOSE_DAY = datetime(2026, 11, 27, 13, 5, tzinfo=EXCHANGE_TZ)


@pytest.fixture
def quotes(db: Session) -> FakeQuoteProvider:
    seed_instruments(db, [Constituent("AAA", "AAA Inc", "Energy", "Oil")])
    return FakeQuoteProvider({"SPY": quote("SPY"), "AAA": quote("AAA")})


def make_jobs(
    session_factory: SessionFactory,
    quotes: FakeQuoteProvider,
    now: datetime,
    history: FakeHistoryProvider | None = None,
    limit: int = 800,
) -> MarketJobs:
    return MarketJobs(session_factory, quotes, history or FakeHistoryProvider(), limit, clock=lambda: now)


def test_quote_sweep_only_runs_while_market_is_open(
    session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    make_jobs(session_factory, quotes, CLOSED).quote_sweep()
    assert quotes.calls == []

    make_jobs(session_factory, quotes, OPEN).quote_sweep()
    assert quotes.calls == ["SPY", "AAA"]


def test_benchmark_quote_fetches_only_spy(session_factory: SessionFactory, quotes: FakeQuoteProvider) -> None:
    make_jobs(session_factory, quotes, OPEN).benchmark_quote()
    assert quotes.calls == ["SPY"]


def test_benchmark_intraday_runs_shortly_after_close(
    session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    last_bar = AFTER_CLOSE.replace(hour=15, minute=55).astimezone(UTC)
    history = FakeHistoryProvider({"SPY": [BarData(last_bar, *[Decimal("600")] * 4, 1000)]})
    make_jobs(session_factory, quotes, AFTER_CLOSE, history).benchmark_intraday()
    make_jobs(session_factory, quotes, AFTER_CLOSE.replace(hour=17), history).benchmark_intraday()

    assert len(history.calls) == 1


def test_benchmark_intraday_fills_in_a_missed_session(
    session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    history = FakeHistoryProvider()

    make_jobs(session_factory, quotes, CLOSED, history).benchmark_intraday()

    assert [(symbol, interval) for symbol, interval, _ in history.calls] == [("SPY", BarInterval.INTRADAY)]


@pytest.mark.parametrize(
    ("now", "runs"),
    [
        (AFTER_CLOSE, True),
        (AFTER_CLOSE.replace(hour=13), False),
        (EARLY_CLOSE_DAY, True),
        (CLOSED.replace(hour=16, minute=5), True),
    ],
    ids=["regular-close", "market-open", "early-close", "weekend-catch-up"],
)
def test_close_of_day_finishes_a_session_that_was_not_recorded(
    db: Session, session_factory: SessionFactory, quotes: FakeQuoteProvider, now: datetime, runs: bool
) -> None:
    make_jobs(session_factory, quotes, now).close_of_day()

    assert bool(quotes.calls) is runs


def test_close_of_day_runs_once_per_session(
    db: Session, session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    jobs = make_jobs(session_factory, quotes, AFTER_CLOSE)

    jobs.close_of_day()
    jobs.close_of_day()

    assert quotes.calls == ["SPY", "AAA"]
    assert jobs.session_recorded(AFTER_CLOSE.date())


def test_run_due_runs_every_job_that_is_due(
    db: Session, session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    from app.services.providers.base import ProfileData

    history = FakeHistoryProvider()
    profiles = FakeProfileProvider({"AAA": ProfileData("AAA", None, None, None, None)})
    jobs = MarketJobs(
        session_factory, quotes, history, 800, clock=lambda: OPEN, profiles=profiles, images=FakeImages()
    )

    jobs.run_due()

    assert quotes.calls == ["SPY", "AAA"]
    assert [(symbol, interval) for symbol, interval, _ in history.calls] == [
        ("SPY", BarInterval.INTRADAY),
        ("SPY", BarInterval.DAILY),
        ("AAA", BarInterval.DAILY),
    ]
    assert profiles.calls == ["AAA"]


def test_backfill_budget_counts_todays_history_calls(
    db: Session, session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    now = datetime(2026, 11, 4, 23, 0, tzinfo=UTC)
    db.add_all(
        [
            FetchRun(
                job_name="daily_backfill",
                status=FetchStatus.OK,
                symbols_ok=500,
                symbols_failed=3,
                started_at=now,
            ),
            FetchRun(job_name="benchmark_intraday", status=FetchStatus.OK, symbols_ok=1, started_at=now),
            FetchRun(job_name="quote_sweep", status=FetchStatus.OK, symbols_ok=504, started_at=now),
            FetchRun(
                job_name="daily_backfill",
                status=FetchStatus.OK,
                symbols_ok=400,
                started_at=datetime(2026, 11, 3, 23, tzinfo=UTC),
            ),
        ]
    )
    db.commit()

    jobs = make_jobs(session_factory, quotes, now)

    assert jobs.history_budget() == 800 - INTRADAY_RESERVE - 504


def test_backfill_skips_when_budget_is_spent(
    db: Session, session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    history = FakeHistoryProvider({"SPY": [bar(datetime(2026, 11, 3).date())]})

    make_jobs(session_factory, quotes, OPEN, history, limit=INTRADAY_RESERVE).daily_backfill()
    assert history.calls == []

    make_jobs(session_factory, quotes, OPEN, history, limit=INTRADAY_RESERVE + 1).daily_backfill()
    assert [c[0] for c in history.calls] == ["SPY"]


def test_scheduler_registers_all_jobs(session_factory: SessionFactory, quotes: FakeQuoteProvider) -> None:
    scheduler = build_scheduler(make_jobs(session_factory, quotes, OPEN))

    assert {job.id for job in scheduler.get_jobs()} == {
        "benchmark_quote",
        "quote_sweep",
        "benchmark_intraday",
        "close_of_day",
        "daily_backfill",
        "initial_sync",
        "profiles",
    }


def test_cron_jobs_fire_on_new_york_time(session_factory: SessionFactory, quotes: FakeQuoteProvider) -> None:
    scheduler = build_scheduler(make_jobs(session_factory, quotes, OPEN))
    cron_jobs = [job for job in scheduler.get_jobs() if isinstance(job.trigger, CronTrigger)]

    assert cron_jobs
    assert all(str(job.trigger.timezone) == "America/New_York" for job in cron_jobs)
    minute_job = scheduler.get_job("benchmark_quote")
    next_fire = minute_job.trigger.get_next_fire_time(None, OPEN + timedelta(seconds=30))
    assert next_fire == OPEN.replace(minute=1)


EVENING = datetime(2026, 11, 18, 22, 35, tzinfo=EXCHANGE_TZ)
TODAYS_CLOSE = datetime(2026, 11, 18, 16, 0, tzinfo=EXCHANGE_TZ)


def downtime_setup(db: Session, session_factory: SessionFactory) -> FakeQuoteProvider:
    seed_instruments(
        db,
        [Constituent("AAA", "AAA Inc", "Energy", "Oil"), Constituent("BBB", "BBB Inc", "Energy", "Oil")],
    )
    two_weeks_ago = datetime(2026, 11, 4, 16, 0, tzinfo=EXCHANGE_TZ)
    earlier = FakeQuoteProvider(
        {"SPY": quote("SPY", as_of=TODAYS_CLOSE), "AAA": quote("AAA", as_of=two_weeks_ago)}
    )
    refresh_quotes(session_factory, earlier, symbols=["SPY", "AAA"])
    return FakeQuoteProvider({s: quote(s, as_of=TODAYS_CLOSE) for s in ("SPY", "AAA", "BBB")})


def test_initial_sync_finishes_a_session_it_slept_through(
    db: Session, session_factory: SessionFactory
) -> None:
    provider = downtime_setup(db, session_factory)
    history = FakeHistoryProvider()
    jobs = make_jobs(session_factory, provider, EVENING, history)

    jobs.initial_sync()

    assert provider.calls == ["SPY", "BBB", "AAA"]
    assert jobs.session_recorded(TODAYS_CLOSE.date())
    assert [(symbol, interval) for symbol, interval, _ in history.calls] == [("SPY", BarInterval.INTRADAY)]


def test_initial_sync_only_refreshes_stale_prices_once_the_session_is_saved(
    db: Session, session_factory: SessionFactory
) -> None:
    provider = downtime_setup(db, session_factory)
    spy = db.scalar(select(Instrument.id).where(Instrument.symbol == "SPY"))
    upsert_bars(db, spy, BarInterval.DAILY, [bar(TODAYS_CLOSE.date())], BarSource.EOD_QUOTE)
    db.commit()
    history = FakeHistoryProvider()

    make_jobs(session_factory, provider, EVENING, history).initial_sync()

    assert provider.calls == ["BBB", "AAA"]
    assert [(symbol, interval) for symbol, interval, _ in history.calls] == [("SPY", BarInterval.INTRADAY)]


def test_update_profiles_does_nothing_without_a_profile_provider(
    session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    make_jobs(session_factory, quotes, OPEN).update_profiles()


def test_update_profiles_uses_the_configured_providers(
    session_factory: SessionFactory, quotes: FakeQuoteProvider
) -> None:
    from app.services.providers.base import ProfileData

    provider = FakeProfileProvider({"AAA": ProfileData("AAA", None, None, None, None)})
    jobs = MarketJobs(
        session_factory,
        quotes,
        FakeHistoryProvider(),
        800,
        clock=lambda: OPEN,
        profiles=provider,
        images=FakeImages(),
    )

    jobs.update_profiles()

    assert provider.calls == ["AAA"]
