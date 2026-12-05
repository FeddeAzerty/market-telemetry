from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class JobStatus(BaseModel):
    status: str
    finished_at: datetime | None
    symbols_ok: int
    symbols_failed: int


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
    demo_data: bool = False
    jobs: dict[str, JobStatus] = {}
