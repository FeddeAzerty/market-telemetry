import logging
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import Settings
from app.core.market_hours import EXCHANGE_TZ, calendar_covers
from app.db.session import SessionLocal
from app.services.http.images import ImageFetcher
from app.services.ingestion.runs import close_interrupted_runs
from app.services.jobs import MarketJobs
from app.services.providers.registry import (
    get_history_provider,
    get_profile_provider,
    get_quote_provider,
)

log = logging.getLogger(__name__)

WEEKDAYS = "mon-fri"


def exchange_cron(**fields: str | int) -> CronTrigger:
    return CronTrigger(timezone=EXCHANGE_TZ, **fields)


def build_scheduler(jobs: MarketJobs) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(
        timezone=EXCHANGE_TZ,
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 120},
    )
    now = datetime.now(EXCHANGE_TZ)

    scheduler.add_job(
        jobs.benchmark_quote,
        exchange_cron(day_of_week=WEEKDAYS, hour="9-15", minute="*"),
        id="benchmark_quote",
    )
    scheduler.add_job(
        jobs.quote_sweep,
        exchange_cron(day_of_week=WEEKDAYS, hour="9-15", minute="*/10"),
        id="quote_sweep",
    )
    scheduler.add_job(
        jobs.benchmark_intraday,
        exchange_cron(day_of_week=WEEKDAYS, hour="9-16", minute="*/5"),
        id="benchmark_intraday",
    )
    scheduler.add_job(
        jobs.close_of_day,
        exchange_cron(day_of_week=WEEKDAYS, hour="13,16", minute=5),
        id="close_of_day",
    )
    scheduler.add_job(
        jobs.daily_backfill,
        exchange_cron(hour=18, minute=0),
        id="daily_backfill",
        next_run_time=now,
    )
    scheduler.add_job(jobs.initial_sync, id="initial_sync", next_run_time=now)
    scheduler.add_job(
        jobs.update_profiles,
        exchange_cron(day_of_week="sat", hour=6, minute=0),
        id="profiles",
        next_run_time=now,
    )
    return scheduler


def start_scheduler(settings: Settings) -> tuple[BackgroundScheduler, MarketJobs]:
    year = datetime.now(EXCHANGE_TZ).year
    if not calendar_covers(year):
        log.warning("NYSE holiday calendar has no entries for %d; update app/core/market_hours.py", year)

    interrupted = close_interrupted_runs(SessionLocal)
    if interrupted:
        log.warning("Marked %d unfinished job runs from a previous process as interrupted", interrupted)

    jobs = MarketJobs(
        session_factory=SessionLocal,
        quotes=get_quote_provider(),
        history=get_history_provider(),
        daily_credit_limit=settings.twelvedata_daily_credits,
        profiles=get_profile_provider(),
        images=ImageFetcher(),
    )
    scheduler = build_scheduler(jobs)
    scheduler.start()
    log.info("Scheduler started with %d jobs", len(scheduler.get_jobs()))
    return scheduler, jobs


def stop_scheduler(scheduler: BackgroundScheduler, jobs: MarketJobs) -> None:
    jobs.stop_event.set()
    scheduler.shutdown(wait=True)
    log.info("Scheduler stopped")
