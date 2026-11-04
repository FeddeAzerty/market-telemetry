import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import FetchRun, FetchStatus

log = logging.getLogger(__name__)

SessionFactory = Callable[[], Session]
StopCheck = Callable[[], bool]
MAX_RECORDED_ERRORS = 20
INTERRUPTED_MESSAGE = "interrupted: server stopped before the run finished"


def never_stop() -> bool:
    return False


@dataclass
class RunStats:
    ok: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)
    run_id: int | None = None
    session_factory: SessionFactory | None = None

    def success(self) -> None:
        self.ok += 1

    def failure(self, symbol: str, exc: Exception) -> None:
        self.failed += 1
        if len(self.errors) < MAX_RECORDED_ERRORS:
            self.errors.append(f"{symbol}: {exc}")

    def checkpoint(self) -> None:
        if self.run_id is None or self.session_factory is None:
            return
        with self.session_factory() as session:
            session.execute(
                update(FetchRun)
                .where(FetchRun.id == self.run_id)
                .values(symbols_ok=self.ok, symbols_failed=self.failed)
            )
            session.commit()

    @property
    def status(self) -> FetchStatus:
        if self.failed == 0:
            return FetchStatus.OK
        return FetchStatus.PARTIAL if self.ok else FetchStatus.FAILED


@contextmanager
def track_run(session_factory: SessionFactory, job_name: str) -> Iterator[RunStats]:
    with session_factory() as session:
        run = FetchRun(job_name=job_name, status=FetchStatus.RUNNING)
        session.add(run)
        session.commit()
        run_id = run.id

    stats = RunStats(run_id=run_id, session_factory=session_factory)
    status: FetchStatus | None = None
    try:
        yield stats
    except Exception as exc:
        status = FetchStatus.FAILED
        stats.errors.insert(0, f"aborted: {exc}")
        raise
    finally:
        status = status or stats.status
        with session_factory() as session:
            run = session.get(FetchRun, run_id)
            run.status = status
            run.finished_at = datetime.now(UTC)
            run.symbols_ok = stats.ok
            run.symbols_failed = stats.failed
            run.error_summary = "\n".join(stats.errors) or None
            session.commit()
        log.info("%s finished: %s (%d ok, %d failed)", job_name, status.value, stats.ok, stats.failed)


def close_interrupted_runs(session_factory: SessionFactory) -> int:
    with session_factory() as session:
        result = session.execute(
            update(FetchRun)
            .where(FetchRun.status == FetchStatus.RUNNING)
            .values(
                status=FetchStatus.FAILED,
                finished_at=datetime.now(UTC),
                error_summary=INTERRUPTED_MESSAGE,
            )
        )
        session.commit()
        return result.rowcount
