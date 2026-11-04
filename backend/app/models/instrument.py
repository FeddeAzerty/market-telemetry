from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import InstrumentKind
from app.models.types import pg_enum

if TYPE_CHECKING:
    from app.models.quote import Quote


class Instrument(TimestampMixin, Base):
    __tablename__ = "instruments"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(12), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    sector: Mapped[str | None] = mapped_column(String(64), index=True)
    sub_industry: Mapped[str | None] = mapped_column(String(128))
    kind: Mapped[InstrumentKind] = mapped_column(pg_enum(InstrumentKind, "instrument_kind"))
    is_sp500_member: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    is_benchmark: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    quote: Mapped["Quote | None"] = relationship(back_populates="instrument", uselist=False)

    def __repr__(self) -> str:
        return f"<Instrument {self.symbol}>"
