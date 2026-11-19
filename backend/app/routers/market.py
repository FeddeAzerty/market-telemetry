from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Instrument, Quote
from app.routers.deps import get_now
from app.schemas.common import ChartRange, ErrorResponse
from app.schemas.market import Chart, Heatmap, MarketBreadth, MarketSummary, Movers
from app.services.queries.charts import build_chart
from app.services.queries.market import (
    find_benchmark,
    heatmap,
    market_breadth,
    market_summary,
    top_movers,
)

router = APIRouter(prefix="/market", tags=["market"])

NOT_SEEDED = {404: {"model": ErrorResponse, "description": "Benchmark not seeded yet"}}


def benchmark(db: Session = Depends(get_db)) -> tuple[Instrument, Quote | None]:
    found = find_benchmark(db)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Benchmark not found; run the seed command")
    return found


@router.get("/summary", response_model=MarketSummary, responses=NOT_SEEDED)
def get_summary(
    db: Session = Depends(get_db),
    found: tuple[Instrument, Quote | None] = Depends(benchmark),
    now: datetime = Depends(get_now),
) -> MarketSummary:
    return market_summary(db, *found, now)


@router.get("/chart", response_model=Chart, responses=NOT_SEEDED)
def get_chart(
    range_: ChartRange = Query("1D", alias="range", description="1D intraday, 1M or 1Y daily"),
    db: Session = Depends(get_db),
    found: tuple[Instrument, Quote | None] = Depends(benchmark),
    now: datetime = Depends(get_now),
) -> Chart:
    return build_chart(db, *found, range_, now)


@router.get("/movers", response_model=Movers)
def get_movers(
    limit: int = Query(5, ge=1, le=25),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> Movers:
    return top_movers(db, now, limit)


@router.get("/breadth", response_model=MarketBreadth)
def get_breadth(db: Session = Depends(get_db), now: datetime = Depends(get_now)) -> MarketBreadth:
    return market_breadth(db, now)


@router.get("/heatmap", response_model=Heatmap)
def get_heatmap(db: Session = Depends(get_db), now: datetime = Depends(get_now)) -> Heatmap:
    return heatmap(db, now)
