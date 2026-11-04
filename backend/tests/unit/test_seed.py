from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Instrument, InstrumentKind
from app.services.ingestion.seed import (
    BENCHMARK_SYMBOL,
    Constituent,
    ConstituentsFileError,
    normalize_symbol,
    read_constituents,
    seed_instruments,
)

HEADER = "symbol,name,sector,sub_industry\n"


def write_csv(tmp_path: Path, body: str, header: str = HEADER) -> Path:
    path = tmp_path / "constituents.csv"
    path.write_text(header + body, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("aapl", "AAPL"), (" MSFT ", "MSFT"), ("BRK-B", "BRK.B"), ("BF/B", "BF.B"), ("BRK.B", "BRK.B")],
)
def test_normalize_symbol(raw: str, expected: str) -> None:
    assert normalize_symbol(raw) == expected


@pytest.mark.parametrize("raw", ["", "AA PL", "TOOLONGSYMBOL1", "$SPY"])
def test_normalize_symbol_rejects_invalid(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_symbol(raw)


def test_read_constituents_parses_rows(tmp_path: Path) -> None:
    path = write_csv(
        tmp_path,
        'AAPL,Apple Inc.,Information Technology,"Technology Hardware, Storage & Peripherals"\n'
        "brk-b,Berkshire Hathaway,Financials,Multi-Sector Holdings\n",
    )
    rows = read_constituents(path)
    assert [r.symbol for r in rows] == ["AAPL", "BRK.B"]
    assert rows[0].sub_industry == "Technology Hardware, Storage & Peripherals"


def test_read_constituents_rejects_duplicates(tmp_path: Path) -> None:
    path = write_csv(tmp_path, "AAPL,Apple,IT,Hardware\naapl,Apple again,IT,Hardware\n")
    with pytest.raises(ConstituentsFileError, match="Line 3: duplicate symbol AAPL"):
        read_constituents(path)


def test_read_constituents_rejects_missing_columns(tmp_path: Path) -> None:
    path = write_csv(tmp_path, "AAPL,Apple\n", header="symbol,name\n")
    with pytest.raises(ConstituentsFileError, match="Missing columns: sector, sub_industry"):
        read_constituents(path)


def test_read_constituents_rejects_blank_name(tmp_path: Path) -> None:
    path = write_csv(tmp_path, "AAPL,,IT,Hardware\n")
    with pytest.raises(ConstituentsFileError, match="Line 2"):
        read_constituents(path)


def test_repo_csv_is_valid() -> None:
    rows = read_constituents(get_settings().constituents_csv)
    assert 495 <= len(rows) <= 510
    assert len({r.sector for r in rows}) == 11
    assert BENCHMARK_SYMBOL not in {r.symbol for r in rows}


def make(symbol: str, name: str = "Co", sector: str = "Energy") -> Constituent:
    return Constituent(symbol=symbol, name=name, sector=sector, sub_industry="Oil")


def test_seed_inserts_constituents_and_benchmark(db: Session) -> None:
    result = seed_instruments(db, [make("AAA"), make("BBB")])

    assert (result.inserted, result.updated, result.removed) == (3, 0, 0)
    spy = db.scalars(select(Instrument).where(Instrument.symbol == BENCHMARK_SYMBOL)).one()
    assert spy.is_benchmark and not spy.is_sp500_member and spy.kind is InstrumentKind.ETF


def test_seed_is_idempotent(db: Session) -> None:
    constituents = [make("AAA"), make("BBB")]
    seed_instruments(db, constituents)
    result = seed_instruments(db, constituents)

    assert (result.inserted, result.updated, result.removed) == (0, 3, 0)
    assert db.scalar(select(func.count()).select_from(Instrument)) == 3


def test_seed_updates_changed_details(db: Session) -> None:
    seed_instruments(db, [make("AAA", name="Old Name", sector="Energy")])
    seed_instruments(db, [make("AAA", name="New Name", sector="Utilities")])

    aaa = db.scalars(select(Instrument).where(Instrument.symbol == "AAA")).one()
    db.refresh(aaa)
    assert (aaa.name, aaa.sector) == ("New Name", "Utilities")


def test_seed_marks_removed_members_without_deleting(db: Session) -> None:
    seed_instruments(db, [make("AAA"), make("BBB")])
    result = seed_instruments(db, [make("AAA")])

    assert result.removed == 1
    bbb = db.scalars(select(Instrument).where(Instrument.symbol == "BBB")).one()
    db.refresh(bbb)
    assert bbb.is_sp500_member is False
    spy = db.scalars(select(Instrument).where(Instrument.symbol == BENCHMARK_SYMBOL)).one()
    assert spy.is_benchmark is True
