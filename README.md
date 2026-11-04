# Market Telemetry

A full-stack app for following the S&P 500 and its constituent companies, on web and mobile from one codebase.

> **Work in progress.** The backend data layer is in place; market data ingestion, the REST API and the Flutter app are being built next.

## Stack

- **Backend:** Python, FastAPI, SQLAlchemy, Alembic, APScheduler
- **Database:** PostgreSQL 16 (Docker Compose)
- **Frontend:** Flutter (web, Android, iOS), Riverpod, fl_chart
- **Market data:** Finnhub (quotes) and Twelve Data (price history), behind a provider-agnostic interface

## Getting started

Requirements: Docker Desktop, Python 3.11+.

```bash
cp .env.example .env            # then add your API keys
docker compose up -d            # Postgres on localhost:5433

cd backend
python -m venv .venv
.venv/Scripts/activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt

alembic upgrade head            # create the schema
python -m app.cli seed          # load the S&P 500 constituents
uvicorn app.main:app --reload   # API docs at http://localhost:8000/docs
```

Run the tests (Postgres must be running):

```bash
cd backend
pytest
```

## Data sources

The S&P 500 constituent list in `backend/data/sp500_constituents.csv` comes from the [datasets/s-and-p-500-companies](https://github.com/datasets/s-and-p-500-companies) project (ODC Public Domain Dedication and License).

## Disclaimer

This project is for educational and portfolio purposes only. Market data may be delayed or inaccurate. **Nothing here is financial advice.**
