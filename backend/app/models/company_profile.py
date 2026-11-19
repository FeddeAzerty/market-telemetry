from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, func
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.db.base import Base


class CompanyProfile(Base):
    __tablename__ = "company_profiles"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    market_cap: Mapped[Decimal | None] = mapped_column(Numeric(20, 2))
    website: Mapped[str | None] = mapped_column(String(255))
    industry: Mapped[str | None] = mapped_column(String(128))
    logo: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
    logo_source_url: Mapped[str | None] = mapped_column(String(512))
    logo_etag: Mapped[str | None] = mapped_column(String(64))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
