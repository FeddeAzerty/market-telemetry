from datetime import UTC, datetime

from fastapi import HTTPException, status

from app.services.ingestion.seed import normalize_symbol


def get_now() -> datetime:
    return datetime.now(UTC)


def parse_symbol(raw: str) -> str:
    try:
        return normalize_symbol(raw)
    except ValueError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown symbol: {raw}") from None
