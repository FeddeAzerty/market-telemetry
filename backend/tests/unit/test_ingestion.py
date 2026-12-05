from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.market_hours import EXCHANGE_TZ
from app.models import BarInterval, BarSource, FetchRun, FetchStatus, Instrument, PriceBar, Quote
from app.services.ingestion.history import (
    backfill_daily,
    prune_intraday,
    record_daily_bars,
    refresh_benchmark_intraday,
    upsert_bars,
)
from app.services.ingestion.quotes import refresh_quotes
from app.services.ingestion.runs import SessionFactory, close_interrupted_runs, track_run
from app.services.ingestion.seed import Constituent, seed_instruments
from app.services.providers.base import AuthError, BarData, SymbolNotFound
from tests.helpers import AS_OF, NOW, FakeHistoryProvider, FakeQuoteProvider, bar, quote


@pytest.fixture
def seeded(db: Session) -> dict[str, int]:
    seed_instruments(db, [Constituent(s, f"{s} Inc", "Energy", "Oil") for s in ("AAA", "BBB", "CCC")])
    return {i.symbol: i.id for i in db.scalars(select(Instrument))}


def latest_run(db: Session, job: str) -> FetchRun:
    return db.scalars(select(FetchRun).where(FetchRun.job_name == job).order_by(FetchRun.id.desc())).first()


def bars_for(db: Session, instrument_id: int, interval: BarInterval) -> list[PriceBar]:
    return list(
        db.scalars(
            select(PriceBar)
            .where(PriceBar.instrument_id == instrument_id, PriceBar.interval == interval)
            .order_by(PriceBar.ts)
        )
    )


def test_refresh_quotes_stores_quotes_and_logs_run(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeQuoteProvider({s: quote(s) for s in ("SPY", "AAA", "BBB", "CCC")})

    stats = refresh_quotes(session_factory, provider)

    assert (stats.ok, stats.failed) == (4, 0)
    assert provider.calls[0] == "SPY"
    stored = db.get(Quote, seeded["AAA"])
    assert stored.price == Decimal("100") and stored.provider == "fake"
    run = latest_run(db, "quote_sweep")
    assert run.status is FetchStatus.OK and run.symbols_ok == 4 and run.finished_at is not None


def test_refresh_quotes_updates_existing_rows(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    symbols = ("SPY", "AAA", "BBB", "CCC")
    refresh_quotes(session_factory, FakeQuoteProvider({s: quote(s, "100") for s in symbols}))
    later = AS_OF + timedelta(minutes=10)
    refresh_quotes(session_factory, FakeQuoteProvider({s: quote(s, "105", later) for s in symbols}))

    stored = db.get(Quote, seeded["AAA"])
    db.refresh(stored)
    assert stored.price == Decimal("105") and stored.as_of == later


def test_snapshots_saved_for_stocks_but_not_benchmark(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    refresh_quotes(session_factory, FakeQuoteProvider({s: quote(s) for s in ("SPY", "AAA", "BBB", "CCC")}))
    refresh_quotes(session_factory, FakeQuoteProvider({s: quote(s) for s in ("SPY", "AAA", "BBB", "CCC")}))

    assert len(bars_for(db, seeded["AAA"], BarInterval.INTRADAY)) == 1
    assert bars_for(db, seeded["SPY"], BarInterval.INTRADAY) == []


def test_one_bad_symbol_does_not_stop_the_sweep(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeQuoteProvider(
        {"SPY": quote("SPY"), "AAA": SymbolNotFound("gone"), "BBB": quote("BBB"), "CCC": quote("CCC")}
    )

    stats = refresh_quotes(session_factory, provider)

    assert (stats.ok, stats.failed) == (3, 1)
    run = latest_run(db, "quote_sweep")
    assert run.status is FetchStatus.PARTIAL
    assert "AAA: gone" in run.error_summary


def test_auth_error_aborts_the_run(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeQuoteProvider({"SPY": AuthError("bad key")})

    with pytest.raises(AuthError):
        refresh_quotes(session_factory, provider)

    run = latest_run(db, "quote_sweep")
    assert run.status is FetchStatus.FAILED
    assert run.error_summary.startswith("aborted: bad key")


def test_stalest_quotes_are_refreshed_first(session_factory: SessionFactory, seeded: dict[str, int]) -> None:
    refresh_quotes(session_factory, FakeQuoteProvider({"BBB": quote("BBB")}), symbols=["BBB"])
    provider = FakeQuoteProvider({s: quote(s) for s in ("SPY", "AAA", "BBB", "CCC")})

    refresh_quotes(session_factory, provider)

    assert provider.calls == ["SPY", "AAA", "CCC", "BBB"]


def test_missing_only_and_stop_check(session_factory: SessionFactory, seeded: dict[str, int]) -> None:
    refresh_quotes(session_factory, FakeQuoteProvider({"AAA": quote("AAA")}), symbols=["AAA"])
    provider = FakeQuoteProvider({s: quote(s) for s in ("SPY", "BBB", "CCC")})

    refresh_quotes(session_factory, provider, missing_only=True, should_stop=lambda: len(provider.calls) >= 2)

    assert provider.calls == ["SPY", "BBB"]


def test_benchmark_intraday_stores_provider_bars(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    bars = [BarData(AS_OF + timedelta(minutes=5 * i), *(Decimal("700"),) * 4, 10) for i in range(3)]

    refresh_benchmark_intraday(session_factory, FakeHistoryProvider({"SPY": bars}))

    stored = bars_for(db, seeded["SPY"], BarInterval.INTRADAY)
    assert len(stored) == 3 and all(b.source is BarSource.PROVIDER for b in stored)


def test_backfill_targets_missing_history_and_respects_budget(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeHistoryProvider(
        {s: [bar(date(2026, 11, 3)), bar(date(2026, 11, 4))] for s in ("SPY", "AAA", "BBB", "CCC")}
    )

    first = backfill_daily(session_factory, provider, max_calls=2, now=NOW)
    second = backfill_daily(session_factory, provider, max_calls=10, now=NOW)
    third = backfill_daily(session_factory, provider, max_calls=10, now=NOW)

    assert (first.ok, second.ok, third.ok) == (2, 2, 0)
    assert [c[0] for c in provider.calls] == ["SPY", "AAA", "BBB", "CCC"]
    assert len(bars_for(db, seeded["CCC"], BarInterval.DAILY)) == 2


def test_backfill_refetches_stale_history(session_factory: SessionFactory, seeded: dict[str, int]) -> None:
    old = {s: [bar(date(2026, 10, 1))] for s in ("SPY", "AAA", "BBB", "CCC")}
    backfill_daily(session_factory, FakeHistoryProvider(old), max_calls=10, now=NOW)
    provider = FakeHistoryProvider(old)

    backfill_daily(session_factory, provider, max_calls=10, now=NOW)

    assert len(provider.calls) == 4


def test_backfill_tops_up_missing_sessions_with_a_short_request(
    session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    last_week = {s: [bar(date(2026, 10, 30))] for s in ("SPY", "AAA", "BBB", "CCC")}
    backfill_daily(session_factory, FakeHistoryProvider(last_week), max_calls=10, now=NOW)
    provider = FakeHistoryProvider(last_week)

    backfill_daily(session_factory, provider, max_calls=10, now=NOW)

    assert {outputsize for _, _, outputsize in provider.calls} == {(NOW.date() - date(2026, 10, 30)).days + 5}


def test_eod_bars_never_overwrite_provider_bars(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    aaa = seeded["AAA"]
    day = date(2026, 11, 4)
    upsert_bars(db, aaa, BarInterval.DAILY, [bar(day, "50", 1000)], BarSource.PROVIDER)
    upsert_bars(db, aaa, BarInterval.DAILY, [bar(day, "99", None)], BarSource.EOD_QUOTE)
    db.commit()
    [stored] = bars_for(db, aaa, BarInterval.DAILY)
    db.refresh(stored)
    assert (stored.close, stored.volume, stored.source) == (Decimal("50"), 1000, BarSource.PROVIDER)

    upsert_bars(db, aaa, BarInterval.DAILY, [bar(day, "51", 1200)], BarSource.PROVIDER)
    db.commit()
    db.refresh(stored)
    assert stored.close == Decimal("51")


def test_record_daily_bars_from_todays_quotes(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    yesterday = AS_OF - timedelta(days=1)
    provider = FakeQuoteProvider(
        {
            "SPY": quote("SPY", "700"),
            "AAA": quote("AAA", "100"),
            "BBB": quote("BBB", "80", yesterday),
            "CCC": SymbolNotFound("x"),
        }
    )
    refresh_quotes(session_factory, provider)

    stats = record_daily_bars(session_factory, date(2026, 11, 4))

    assert stats.ok == 2
    [aaa_bar] = bars_for(db, seeded["AAA"], BarInterval.DAILY)
    assert aaa_bar.ts == datetime(2026, 11, 4, tzinfo=UTC)
    assert (aaa_bar.open, aaa_bar.high, aaa_bar.low, aaa_bar.close) == (
        Decimal("99"),
        Decimal("102"),
        Decimal("98"),
        Decimal("100"),
    )
    assert aaa_bar.source is BarSource.EOD_QUOTE and aaa_bar.volume is None
    assert bars_for(db, seeded["BBB"], BarInterval.DAILY) == []


def test_daily_bar_uses_exchange_date_not_utc_date(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    late_evening_ny = datetime(2026, 11, 4, 20, 30, tzinfo=EXCHANGE_TZ)
    refresh_quotes(
        session_factory, FakeQuoteProvider({"AAA": quote("AAA", "100", late_evening_ny)}), symbols=["AAA"]
    )

    assert record_daily_bars(session_factory, date(2026, 11, 4)).ok == 1
    assert record_daily_bars(session_factory, date(2026, 11, 5)).ok == 0


def test_prune_intraday_keeps_recent_and_daily_bars(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    aaa = seeded["AAA"]
    old, recent = NOW - timedelta(days=8), NOW - timedelta(days=1)
    upsert_bars(
        db,
        aaa,
        BarInterval.INTRADAY,
        [BarData(old, *(Decimal(1),) * 4, None), BarData(recent, *(Decimal(1),) * 4, None)],
        BarSource.SNAPSHOT,
    )
    upsert_bars(db, aaa, BarInterval.DAILY, [bar(date(2026, 1, 5))], BarSource.PROVIDER)
    db.commit()

    assert prune_intraday(session_factory, NOW) == 1
    assert [b.ts for b in bars_for(db, aaa, BarInterval.INTRADAY)] == [recent]
    assert len(bars_for(db, aaa, BarInterval.DAILY)) == 1


def test_checkpoint_saves_progress_while_running(db: Session, session_factory: SessionFactory) -> None:
    with track_run(session_factory, "demo") as stats:
        stats.success()
        stats.success()
        stats.checkpoint()
        run = db.get(FetchRun, stats.run_id)
        db.refresh(run)
        assert (run.status, run.symbols_ok) == (FetchStatus.RUNNING, 2)


def test_close_interrupted_runs_keeps_progress(db: Session, session_factory: SessionFactory) -> None:
    db.add(FetchRun(job_name="daily_backfill", status=FetchStatus.RUNNING, symbols_ok=120))
    db.add(FetchRun(job_name="quote_sweep", status=FetchStatus.OK, symbols_ok=504))
    db.commit()

    assert close_interrupted_runs(session_factory) == 1

    run = latest_run(db, "daily_backfill")
    db.refresh(run)
    assert (run.status, run.symbols_ok) == (FetchStatus.FAILED, 120)
    assert run.error_summary.startswith("interrupted")
