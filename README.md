# Market Telemetry

A full-stack app for following the S&P 500 and its 503 constituent companies: live prices, daily movers and price charts, on web, Android and Windows from one Flutter codebase.

A Python backend collects market data from free providers on a schedule, respects their rate limits, and caches everything in PostgreSQL. The app only ever talks to that backend.

**Live demo:** [market-telemetry.pages.dev](https://market-telemetry.pages.dev). It uses simulated prices, and the first load can take up to a minute while the free server wakes up.

> **Not financial advice.** This is an educational portfolio project. Prices come from free data tiers and may be delayed or incomplete. The hosted demo uses simulated prices (see [Hosting](#hosting)).

## Screenshots

| Dashboard | Companies | Company detail |
| --- | --- | --- |
| ![Dashboard](docs/screenshots/dashboard.png) | ![Companies](docs/screenshots/companies.png) | ![Company detail](docs/screenshots/company-detail.png) |

| Dashboard on a phone | Companies on a phone | Dark mode |
| --- | --- | --- |
| ![Dashboard on a phone](docs/screenshots/dashboard-mobile.png) | ![Companies on a phone](docs/screenshots/companies-mobile.png) | ![Dark mode](docs/screenshots/company-detail-dark.png) |

## Features

- **Dashboard:** the S&P 500's latest value and daily change, market breadth (how many stocks are up and down), a 1D / 1M / 1Y chart, the day's top gainers and losers, and a sector heatmap of every company sized by market cap. It refreshes every 60 seconds while the market is open.
- **Companies:** all S&P 500 constituents with logos, search by ticker or name, sector filters, sorting (including by market cap) and paging. Desktop gets a sortable table and phones get a card list.
- **Company detail:** price, daily change, market cap and website, 1W / 1M / YTD / 1Y performance, a 52-week range bar, open / high / low / previous close, and a price chart that can be compared against the S&P 500.
- **Honest data:** the S&P 500 is shown through the SPY ETF and labeled as such. Every price carries an "as of" time, and quotes that aren't from the latest trading session are flagged and left out of top movers.
- **Responsive and accessible:** a navigation rail on wide screens, a bottom bar on phones, light and dark themes, and layouts tested at 2× text size.

## Architecture

```mermaid
flowchart LR
    subgraph Client
        app["Flutter app<br/>web · Android · iOS · Windows"]
    end
    subgraph Backend["FastAPI backend"]
        api["REST API<br/>/api/v1"]
        jobs["Scheduled jobs<br/>APScheduler"]
        providers["Provider layer<br/>rate limiter + retries"]
    end
    db[("PostgreSQL")]
    finnhub["Finnhub<br/>live quotes"]
    twelve["Twelve Data<br/>price history"]

    app -- HTTP/JSON --> api
    api -- reads --> db
    jobs -- writes --> db
    jobs --> providers
    providers --> finnhub
    providers --> twelve
```

User requests never reach a market data provider. They read from PostgreSQL, which the scheduled jobs keep up to date. Running locally, APScheduler runs these jobs inside the backend:

| Job | When (New York time) | What it does |
| --- | --- | --- |
| SPY quote | Every minute while the market is open | Keeps the headline number fresh |
| Quote sweep | Every 10 minutes while the market is open | Refreshes all 504 quotes, oldest first (~9 min at 55 calls/min) |
| SPY intraday | Every 5 minutes while the market is open | 5-minute bars for the dashboard chart, and the last session's bars if they are missing |
| Close of day | Just after the close, including 1pm early closes | Final sweep, saves each company's daily bar, prunes old intraday data. A session that was missed is finished on the next run |
| History fill | At startup and 18:00 | Fills or repairs one year of daily history within the daily API budget |
| Company profiles | At startup and Saturdays 06:00 | Market cap, website and logo for each company, refreshed weekly |
| Catch-up | At startup | Refreshes any price that isn't from the latest trading session, plus SPY's latest 5-minute bars, so the backend recovers after downtime |

The jobs know the NYSE calendar, including holidays and early closes. Every run is logged in the database, so the API can report freshness and a restart never loses progress. Each job also checks for itself whether it is due, which lets the hosted version run them all from one command on a timer.

## Tech stack

| Layer | Technology |
| --- | --- |
| API | Python 3.11, FastAPI, Pydantic v2 |
| Data | PostgreSQL 16, SQLAlchemy 2.1, Alembic |
| Jobs | APScheduler, httpx, tenacity |
| Hosting | Docker, Render, Neon, Cloudflare Pages, GitHub Actions |
| App | Flutter (web, Android, iOS, Windows), Riverpod 3, go_router, fl_chart |
| Market data | Finnhub (quotes), Twelve Data (history), behind a provider-agnostic interface |
| Quality | pytest + respx, flutter_test, ruff, flutter analyze |

## Project structure

```
market-telemetry/
├── .github/workflows/            CI, deploys and the scheduled market data job
├── docker-compose.yml            PostgreSQL (port 5433) with an auto-created test database
├── render.yaml                   Render blueprint for the hosted API
├── .env.example                  Configuration template
├── backend/
│   ├── app/
│   │   ├── core/                 Settings, logging, NYSE market calendar
│   │   ├── models/               SQLAlchemy models
│   │   ├── schemas/              Pydantic response models
│   │   ├── routers/              API endpoints
│   │   ├── services/
│   │   │   ├── providers/        Finnhub and Twelve Data adapters, simulated demo market
│   │   │   ├── http/             Rate limiter and retrying HTTP client
│   │   │   ├── ingestion/        Seeding, quote sweeps, history, run tracking
│   │   │   ├── queries/          Read-side logic for the API
│   │   │   ├── jobs.py           Scheduled job definitions
│   │   │   └── scheduler.py      APScheduler setup
│   │   ├── cli.py                Manual commands (seed, quotes, backfill, ...)
│   │   └── main.py               FastAPI app
│   ├── alembic/                  Database migrations
│   ├── data/                     S&P 500 constituents CSV
│   ├── Dockerfile                API image
│   └── tests/                    Unit and API tests, recorded provider responses
├── frontend/
│   ├── lib/
│   │   ├── core/                 API client, retry policy, formatters
│   │   ├── models/               Typed API models
│   │   ├── providers/            Riverpod state
│   │   ├── screens/              Dashboard, companies, company detail
│   │   └── widgets/              Charts, badges, shared layout
│   └── test/                     Widget and unit tests, recorded API responses
└── docs/screenshots/
```

## Getting started

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- Python 3.11 or newer
- Flutter 3.32 or newer (Android Studio for the Android emulator; Visual Studio 2022 with "Desktop development with C++" for the Windows app)
- Free API keys from [Finnhub](https://finnhub.io/register) and [Twelve Data](https://twelvedata.com/pricing)

### 1. Configure

```bash
cp .env.example .env
```

Add your `FINNHUB_API_KEY` and `TWELVEDATA_API_KEY` to `.env`. It is git-ignored.

### 2. Start the database

```bash
docker compose up -d
```

### 3. Run the backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt

alembic upgrade head            # create the schema
python -m app.cli seed          # load the S&P 500 constituents
uvicorn app.main:app --port 8000
```

Interactive API docs are at http://localhost:8000/docs.

On first start, the scheduler fetches a quote for every company (about 9 minutes) and fills a year of price history in the background (about 75 minutes, limited by Twelve Data's free tier of 8 calls per minute). The app works while this runs; charts fill in as history arrives. After the backend has been off for a while, startup refreshes every out-of-date price the same way (SPY first).

### 4. Run the app

```bash
cd frontend
flutter pub get
flutter run -d windows           # Windows desktop app
flutter run                      # Android emulator or a connected device
flutter run -d edge --web-port 8080   # or a browser (Chrome works too)
```

The app connects to `http://localhost:8000` (or `10.0.2.2:8000` from the Android emulator). To point it at another backend:

```bash
flutter run --dart-define=API_BASE_URL=https://example.com/api/v1
```

For web, keep `--web-port 8080`: the backend's CORS settings allow that origin by default (`CORS_ORIGINS` in `.env`).

## Hosting

The live demo runs entirely on free tiers:

```mermaid
flowchart LR
    browser["Browser"] -- loads app --> pages["Cloudflare Pages<br/>Flutter web build"]
    browser -- HTTP/JSON --> api["Render<br/>FastAPI in Docker"]
    api -- "reads, and runs jobs while awake" --> db[("Neon<br/>PostgreSQL")]
    cron["GitHub Actions<br/>every 15 min on weekdays"] -- run-due --> db
    ci["GitHub Actions CI<br/>test and deploy"] --> pages
```

| Part | Service | How it works |
| --- | --- | --- |
| Web app | Cloudflare Pages | Built and published by CI on every push to `main` |
| API | Render free web service | Runs `backend/Dockerfile`, applies migrations on start, and deploys on every push to `main`. It sleeps after 15 minutes without visitors, so the app shows a "waking up" screen while it starts |
| Jobs | Render and GitHub Actions | While awake, the API runs the scheduled jobs itself, and on waking it catches up on anything it missed in a few seconds. GitHub Actions also runs `python -m app.cli run-due` every 15 minutes on weekdays, so prices move even when nobody is visiting |
| Database | Neon free PostgreSQL | |

**Why simulated prices:** Finnhub's and Twelve Data's free plans are for personal use and don't allow showing their data on a public website. The hosted demo sets the providers to `demo` and says so on every page. Run the project locally with your own keys to see real prices.

GitHub pauses scheduled workflows in public repositories after 60 days without activity. If the demo's prices stop moving, re-enable the "Market data" workflow in the Actions tab.

To host your own copy:

1. Create a free Neon project and copy its connection string.
2. In the GitHub repository settings, add the secrets `DATABASE_URL`, `CLOUDFLARE_API_TOKEN` (permission: Account, Cloudflare Pages, Edit) and `CLOUDFLARE_ACCOUNT_ID`, and the variables `HOSTING_ENABLED=true` and `API_BASE_URL=https://<your-service>.onrender.com/api/v1`.
3. On Render, create a Blueprint from this repository and set `DATABASE_URL` and `CORS_ORIGINS=https://<your-project>.pages.dev`.
4. Run the CI workflow, then run "Market data" once to fill a year of history.

## API

All endpoints are under `/api/v1` and documented at `/docs`.

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/health` | Database status, the latest run of each job, and whether prices are simulated |
| GET | `/market/summary` | S&P 500 proxy (SPY) quote, market open/closed, last refresh |
| GET | `/market/chart?range=1D\|1M\|1Y` | SPY price series |
| GET | `/market/movers?limit=5` | Top gainers and losers |
| GET | `/market/breadth` | How many stocks are up, down and unchanged today |
| GET | `/market/heatmap` | Companies grouped by sector with market cap and daily change |
| GET | `/companies?search=&sector=&sort=&order=&page=&page_size=` | Paged, filterable, sortable company list |
| GET | `/companies/sectors` | Sector names |
| GET | `/companies/{symbol}` | Company details, latest quote, performance and 52-week range |
| GET | `/companies/{symbol}/chart?range=1D\|1M\|1Y&compare=true` | Company price series, optionally with aligned S&P 500 closes |
| GET | `/companies/{symbol}/logo` | Company logo (PNG, cached with ETag) |

## Testing

```bash
cd backend
pytest                  # 194 tests, against a real PostgreSQL test database
ruff check . && ruff format --check .

cd frontend
flutter test            # 71 tests
flutter analyze
```

GitHub Actions runs all of these on every push. Backend tests use recorded responses from the real provider APIs, so they never hit the network or spend API credits. Flutter widget tests run the full app (UI, state, API client, JSON parsing) against recorded responses from the real backend.

## Manual commands

```bash
cd backend
python -m app.cli seed                       # reload constituents from the CSV
python -m app.cli quotes [--symbols AAPL,MSFT] [--missing-only]
python -m app.cli backfill [--max-calls 50] [--symbols AAPL]
python -m app.cli intraday                   # SPY 5-minute bars
python -m app.cli daily-bars [--date 2026-11-04]
python -m app.cli profiles [--symbols AAPL]   # market cap, website and logo
python -m app.cli run-due                    # every scheduled job that is due right now
```

## Engineering highlights

- **Rate limits respected:** a shared, thread-safe limiter per provider runs just under each free tier's limit. Temporary failures retry with exponential backoff and jitter, and a 429 pauses every job using that provider for a full rate-limit window. Twelve Data's daily budget is counted from the database, so restarts can't overspend it.
- **Provider-agnostic:** quotes, history and profiles are separate interfaces, chosen in `.env`. Adding another provider means one adapter file.
- **Simulated market for the demo:** the `demo` provider generates repeatable prices from random walks with market and sector moves, so sectors rise and fall together like real ones. It plugs into the same interfaces, so the hosted demo needs no API keys and doesn't republish anyone's data.
- **Exact prices:** stored as `NUMERIC`, never floats.
- **Light logos:** logos are fetched once, shrunk to 128 px (about 5 KB each, down from about 50 KB) and served by the API with `ETag` caching, so the app never calls the data provider directly.
- **Hand-written heatmap layout:** a squarified treemap algorithm, unit-tested for exact areas, no overlaps and near-square tiles.
- **Time zones handled explicitly:** market hours and job schedules run on New York time. Daily bars are keyed by trading date, and intraday data is stored in UTC.
- **Restart-safe jobs:** runs save their progress as they go, stop cleanly between tickers, and are marked interrupted if the process dies.
- **Jobs that catch up:** each job checks the database for what is missing (an unsaved trading session, a gap in daily history, an empty chart) rather than trusting the clock, so a sleeping server or a late scheduled run never leaves holes.

## Limitations

- The S&P 500 index itself requires a paid data plan, so the app shows the SPY ETF, which tracks it closely, and labels it clearly.
- Company intraday charts are built from the backend's own quote samples (about every 10 minutes locally, every 15 minutes in the hosted demo); SPY gets true 5-minute bars.
- Free-tier data may be delayed.
- iOS builds require a Mac.
- The hosted demo's server sleeps when idle, so the first visit can take up to a minute.

## Data sources

- Market data, company profiles and logos: [Finnhub](https://finnhub.io) and [Twelve Data](https://twelvedata.com). Company logos are trademarks of their respective owners.
- S&P 500 constituents: [datasets/s-and-p-500-companies](https://github.com/datasets/s-and-p-500-companies) (Open Data Commons Public Domain Dedication and License).

## Disclaimer

This project is for educational and portfolio purposes only. Market data may be delayed, incomplete or inaccurate. **Nothing here is financial advice**, and it should not be used to make investment decisions.

S&P 500 is a trademark of S&P Dow Jones Indices LLC. This project is not affiliated with or endorsed by S&P Dow Jones Indices or any data provider.
