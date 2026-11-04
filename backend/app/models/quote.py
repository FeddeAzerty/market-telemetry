from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.types import Percent, Price

if TYPE_CHECKING:
    from app.models.instrument import Instrument


class Quote(Base):
    __tablename__ = "quotes"

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    price: Mapped[Decimal] = mapped_column(Price)
    change: Mapped[Decimal | None] = mapped_column(Price)
    change_pct: Mapped[Decimal | None] = mapped_column(Percent, index=True)
    open: Mapped[Decimal | None] = mapped_column(Price)
    high: Mapped[Decimal | None] = mapped_column(Price)
    low: Mapped[Decimal | None] = mapped_column(Price)
    prev_close: Mapped[Decimal | None] = mapped_column(Price)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    provider: Mapped[str] = mapped_column(String(32))

    instrument: Mapped["Instrument"] = relationship(back_populates="quote")
