from collections.abc import Callable
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.core.market_hours import EXCHANGE_TZ
from tests.api.conftest import MARKET_OPEN_NOW


def test_summary_labels_spy_as_proxy(api: TestClient) -> None:
    body = api.get("/api/v1/market/summary").json()

    assert body["symbol"] == "SPY"
    assert body["is_proxy"] is True
    assert "S&P 500" in body["proxy_label"]
    assert body["market_open"] is True
    assert body["quote"]["price"] == 700.0
    assert body["quote"]["change_pct"] == 0.5
    assert body["quote"]["is_stale"] is False


def test_prices_are_json_numbers_not_strings(api: TestClient) -> None:
    quote = api.get("/api/v1/market/summary").json()["quote"]

    assert all(isinstance(quote[k], float) for k in ("price", "change", "change_pct", "prev_close"))


def test_summary_404_before_seeding(at_time: Callable[[datetime], TestClient]) -> None:
    response = at_time(MARKET_OPEN_NOW).get("/api/v1/market/summary")

    assert response.status_code == 404
    assert "seed" in response.json()["detail"]


def test_market_closed_on_weekend(at_time: Callable[[datetime], TestClient], market: dict) -> None:
    saturday = datetime(2026, 11, 7, 12, 0, tzinfo=EXCHANGE_TZ)

    assert at_time(saturday).get("/api/v1/market/summary").json()["market_open"] is False


def test_intraday_chart_uses_todays_bars_plus_live_quote(api: TestClient) -> None:
    body = api.get("/api/v1/market/chart", params={"range": "1D"}).json()

    closes = [p["close"] for p in body["points"]]
    assert closes == [697, 698, 699, 700, 701, 700]
    assert body["interval"] == "5min"
    assert body["baseline"] == pytest.approx(696.5174)
    assert body["change"] == pytest.approx(3.4826)
    assert body["change_pct"] == pytest.approx(0.5, abs=1e-3)


def test_chart_rejects_unknown_range(api: TestClient) -> None:
    assert api.get("/api/v1/market/chart", params={"range": "5Y"}).status_code == 422


def test_movers_split_gainers_and_losers_and_skip_stale(api: TestClient) -> None:
    body = api.get("/api/v1/market/movers").json()

    assert [m["symbol"] for m in body["gainers"]] == ["AAA", "CCC"]
    assert [m["symbol"] for m in body["losers"]] == ["BBB"]
    assert "DDD" not in {m["symbol"] for m in body["gainers"] + body["losers"]}
    assert "SPY" not in {m["symbol"] for m in body["gainers"] + body["losers"]}


def test_movers_limit(api: TestClient) -> None:
    body = api.get("/api/v1/market/movers", params={"limit": 1}).json()

    assert [m["symbol"] for m in body["gainers"]] == ["AAA"]
    assert api.get("/api/v1/market/movers", params={"limit": 0}).status_code == 422


def test_yesterdays_quotes_are_fresh_before_todays_open(
    at_time: Callable[[datetime], TestClient], market: dict
) -> None:
    next_morning = datetime(2026, 11, 4, 8, 0, tzinfo=EXCHANGE_TZ)
    client = at_time(next_morning)

    detail = client.get("/api/v1/companies/DDD").json()
    movers = client.get("/api/v1/market/movers").json()

    assert detail["quote"]["is_stale"] is False
    assert movers["gainers"][0]["symbol"] == "DDD"
