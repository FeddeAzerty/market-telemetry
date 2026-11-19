from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.routers.deps import get_now, parse_symbol
from app.schemas.common import ChartRange, ErrorResponse
from app.schemas.company import CompanyDetail, CompanyPage, SortField, SortOrder
from app.schemas.market import Chart
from app.services.queries.charts import build_chart
from app.services.queries.companies import (
    CompanyRecord,
    company_detail,
    find_company,
    find_logo,
    list_companies,
    list_sectors,
)
from app.services.queries.market import find_benchmark

router = APIRouter(prefix="/companies", tags=["companies"])

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Unknown or non-member symbol"}}
LOGO_CACHE = "public, max-age=86400"


def company(symbol: str, db: Session = Depends(get_db)) -> CompanyRecord:
    found = find_company(db, parse_symbol(symbol))
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown symbol: {symbol}")
    return found


@router.get("", response_model=CompanyPage)
def get_companies(
    search: str | None = Query(None, max_length=50, description="Matches ticker or company name"),
    sector: str | None = Query(None, max_length=64),
    sort: SortField = "symbol",
    order: SortOrder = "asc",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> CompanyPage:
    return list_companies(db, now, search, sector, sort, order, page, page_size)


@router.get("/sectors", response_model=list[str])
def get_sectors(db: Session = Depends(get_db)) -> list[str]:
    return list_sectors(db)


@router.get("/{symbol}", response_model=CompanyDetail, responses=NOT_FOUND)
def get_company(
    found: CompanyRecord = Depends(company),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> CompanyDetail:
    return company_detail(db, found, now)


@router.get(
    "/{symbol}/logo",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}, 304: {"description": "Logo unchanged"}, **NOT_FOUND},
)
def get_company_logo(
    symbol: str,
    if_none_match: str | None = Header(None),
    db: Session = Depends(get_db),
) -> Response:
    found = find_logo(db, parse_symbol(symbol))
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No logo for {symbol}")
    logo, etag = found
    headers = {"ETag": f'"{etag}"', "Cache-Control": LOGO_CACHE}
    if if_none_match == headers["ETag"]:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(content=logo, media_type="image/png", headers=headers)


@router.get("/{symbol}/chart", response_model=Chart, responses=NOT_FOUND)
def get_company_chart(
    range_: ChartRange = Query("1D", alias="range", description="1D intraday, 1M or 1Y daily"),
    compare: bool = Query(False, description="Include S&P 500 proxy closes aligned to each point"),
    found: CompanyRecord = Depends(company),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> Chart:
    benchmark = find_benchmark(db) if compare else None
    return build_chart(db, found.instrument, found.quote, range_, now, benchmark=benchmark)
