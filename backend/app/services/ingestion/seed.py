import csv
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import literal_column, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Instrument, InstrumentKind

BENCHMARK_SYMBOL = "SPY"
BENCHMARK_NAME = "SPDR S&P 500 ETF Trust"
REQUIRED_COLUMNS = ("symbol", "name", "sector", "sub_industry")
SYMBOL_PATTERN = re.compile(r"^[A-Z0-9.]{1,12}$")


class ConstituentsFileError(ValueError):
    pass


@dataclass(frozen=True)
class Constituent:
    symbol: str
    name: str
    sector: str
    sub_industry: str


@dataclass(frozen=True)
class SeedResult:
    inserted: int
    updated: int
    removed: int


def normalize_symbol(raw: str) -> str:
    symbol = raw.strip().upper().replace("-", ".").replace("/", ".")
    if not SYMBOL_PATTERN.fullmatch(symbol):
        raise ValueError(f"Invalid ticker symbol: {raw!r}")
    return symbol


def read_constituents(path: Path) -> list[Constituent]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [col for col in REQUIRED_COLUMNS if col not in (reader.fieldnames or [])]
        if missing:
            raise ConstituentsFileError(f"Missing columns: {', '.join(missing)}")

        constituents: dict[str, Constituent] = {}
        for line_no, row in enumerate(reader, start=2):
            values = {col: (row.get(col) or "").strip() for col in REQUIRED_COLUMNS}
            if not values["symbol"] or not values["name"]:
                raise ConstituentsFileError(f"Line {line_no}: symbol and name are required")
            try:
                symbol = normalize_symbol(values["symbol"])
            except ValueError as exc:
                raise ConstituentsFileError(f"Line {line_no}: {exc}") from exc
            if symbol in constituents:
                raise ConstituentsFileError(f"Line {line_no}: duplicate symbol {symbol}")
            constituents[symbol] = Constituent(
                symbol=symbol,
                name=values["name"],
                sector=values["sector"],
                sub_industry=values["sub_industry"],
            )
    return list(constituents.values())


def seed_instruments(session: Session, constituents: list[Constituent]) -> SeedResult:
    rows = [
        {
            "symbol": c.symbol,
            "name": c.name,
            "sector": c.sector or None,
            "sub_industry": c.sub_industry or None,
            "kind": InstrumentKind.STOCK,
            "is_sp500_member": True,
            "is_benchmark": False,
        }
        for c in constituents
    ]
    rows.append(
        {
            "symbol": BENCHMARK_SYMBOL,
            "name": BENCHMARK_NAME,
            "sector": None,
            "sub_industry": None,
            "kind": InstrumentKind.ETF,
            "is_sp500_member": False,
            "is_benchmark": True,
        }
    )

    stmt = insert(Instrument).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Instrument.symbol],
        set_={
            col: stmt.excluded[col]
            for col in ("name", "sector", "sub_industry", "kind", "is_sp500_member", "is_benchmark")
        },
    ).returning(literal_column("(xmax = 0)").label("inserted"))
    flags = session.execute(stmt).scalars().all()
    inserted = sum(1 for was_inserted in flags if was_inserted)

    current = {c.symbol for c in constituents}
    removed = session.execute(
        update(Instrument)
        .where(
            Instrument.is_sp500_member.is_(True),
            Instrument.is_benchmark.is_(False),
            Instrument.symbol.not_in(current),
        )
        .values(is_sp500_member=False)
    ).rowcount

    session.commit()
    return SeedResult(inserted=inserted, updated=len(flags) - inserted, removed=removed)
