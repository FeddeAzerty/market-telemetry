import argparse
import logging
from datetime import UTC, date, datetime
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.market_hours import latest_trading_day
from app.db.session import SessionLocal
from app.services.http.images import ImageFetcher
from app.services.ingestion.history import (
    backfill_daily,
    record_daily_bars,
    refresh_benchmark_intraday,
)
from app.services.ingestion.profiles import refresh_profiles
from app.services.ingestion.quotes import refresh_quotes
from app.services.ingestion.runs import close_interrupted_runs
from app.services.ingestion.seed import read_constituents, seed_instruments
from app.services.jobs import MarketJobs
from app.services.providers.registry import (
    get_history_provider,
    get_profile_provider,
    get_quote_provider,
)

log = logging.getLogger(__name__)


def symbol_list(raw: str | None) -> list[str] | None:
    return [s.strip().upper() for s in raw.split(",") if s.strip()] if raw else None


def cmd_seed(args: argparse.Namespace) -> None:
    path = Path(args.csv) if args.csv else get_settings().constituents_csv
    constituents = read_constituents(path)
    with SessionLocal() as session:
        result = seed_instruments(session, constituents)
    log.info(
        "Seeded %d constituents from %s: %d inserted, %d updated, %d removed from index",
        len(constituents),
        path.name,
        result.inserted,
        result.updated,
        result.removed,
    )


def cmd_quotes(args: argparse.Namespace) -> None:
    refresh_quotes(
        SessionLocal,
        get_quote_provider(),
        job_name="manual_quotes",
        symbols=symbol_list(args.symbols),
        missing_only=args.missing_only,
    )


def cmd_backfill(args: argparse.Namespace) -> None:
    jobs = MarketJobs(
        SessionLocal,
        get_quote_provider(),
        get_history_provider(),
        daily_credit_limit=get_settings().twelvedata_daily_credits,
    )
    budget = jobs.history_budget()
    max_calls = min(args.max_calls, budget) if args.max_calls else budget
    log.info("Backfilling up to %d symbols (%d calls left in today's budget)", max_calls, budget)
    backfill_daily(
        SessionLocal, get_history_provider(), max_calls=max_calls, symbols=symbol_list(args.symbols)
    )


def cmd_profiles(args: argparse.Namespace) -> None:
    images = ImageFetcher()
    try:
        refresh_profiles(SessionLocal, get_profile_provider(), images, symbols=symbol_list(args.symbols))
    finally:
        images.close()


def cmd_run_due(_: argparse.Namespace) -> None:
    interrupted = close_interrupted_runs(SessionLocal)
    if interrupted:
        log.warning("Marked %d unfinished job runs as interrupted", interrupted)
    images = ImageFetcher()
    try:
        MarketJobs(
            SessionLocal,
            get_quote_provider(),
            get_history_provider(),
            daily_credit_limit=get_settings().twelvedata_daily_credits,
            profiles=get_profile_provider(),
            images=images,
        ).run_due()
    finally:
        images.close()


def cmd_intraday(_: argparse.Namespace) -> None:
    refresh_benchmark_intraday(SessionLocal, get_history_provider())


def cmd_daily_bars(args: argparse.Namespace) -> None:
    day = date.fromisoformat(args.date) if args.date else latest_trading_day(datetime.now(UTC))
    record_daily_bars(SessionLocal, day)


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed", help="Load S&P 500 constituents from CSV")
    seed.add_argument("--csv", help="Path to a constituents CSV (defaults to backend/data)")
    seed.set_defaults(func=cmd_seed)

    quotes = sub.add_parser("quotes", help="Fetch latest quotes")
    quotes.add_argument("--symbols", help="Comma-separated tickers (defaults to all)")
    quotes.add_argument("--missing-only", action="store_true", help="Only tickers without a quote")
    quotes.set_defaults(func=cmd_quotes)

    backfill = sub.add_parser("backfill", help="Fetch 1 year of daily history where missing")
    backfill.add_argument("--max-calls", type=int, help="Cap on API calls (defaults to today's budget)")
    backfill.add_argument("--symbols", help="Comma-separated tickers (defaults to all that need it)")
    backfill.set_defaults(func=cmd_backfill)

    profiles = sub.add_parser("profiles", help="Fetch company profiles and logos older than a week")
    profiles.add_argument("--symbols", help="Comma-separated tickers (defaults to all that need it)")
    profiles.set_defaults(func=cmd_profiles)

    intraday = sub.add_parser("intraday", help="Fetch SPY 5-minute bars")
    intraday.set_defaults(func=cmd_intraday)

    daily = sub.add_parser("daily-bars", help="Build daily bars from stored quotes")
    daily.add_argument("--date", help="Trading date YYYY-MM-DD (defaults to the latest)")
    daily.set_defaults(func=cmd_daily_bars)

    run_due = sub.add_parser("run-due", help="Run every scheduled job that is due right now")
    run_due.set_defaults(func=cmd_run_due)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
