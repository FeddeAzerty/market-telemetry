from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import FetchRun
from app.schemas.health import HealthResponse, JobStatus

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return HealthResponse(status="degraded", database="unavailable")

    latest = db.scalars(
        select(FetchRun)
        .ext(distinct_on(FetchRun.job_name))
        .order_by(FetchRun.job_name, FetchRun.started_at.desc())
    )
    jobs = {
        run.job_name: JobStatus(
            status=run.status.value,
            finished_at=run.finished_at,
            symbols_ok=run.symbols_ok,
            symbols_failed=run.symbols_failed,
        )
        for run in latest
    }
    return HealthResponse(status="ok", database="ok", jobs=jobs)
