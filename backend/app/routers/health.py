from fastapi import APIRouter, Depends
from sqlalchemy import exists, select, text
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import FetchRun, Quote
from app.schemas.health import HealthResponse, JobStatus
from app.services.providers import demo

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
    demo_data = bool(db.scalar(select(exists().where(Quote.provider == demo.NAME))))
    return HealthResponse(status="ok", database="ok", demo_data=demo_data, jobs=jobs)
