import argparse
import logging
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.services.ingestion.seed import read_constituents, seed_instruments

log = logging.getLogger(__name__)


def cmd_seed(args: argparse.Namespace) -> None:
    path = Path(args.csv) if args.csv else get_settings().constituents_csv
    constituents = read_constituents(path)
    with SessionLocal() as session:
        result = seed_instruments(session, constituents)
    log.info(
        "Seeded %d constituents from %s: %d inserted, %d updated, %d removed from index",
        len(constituents), path.name, result.inserted, result.updated, result.removed,
    )


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed", help="Load S&P 500 constituents from CSV")
    seed.add_argument("--csv", help="Path to a constituents CSV (defaults to backend/data)")
    seed.set_defaults(func=cmd_seed)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
