from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.services.ingestion.profiles import logo_etag
from tests.api.conftest import spy_close_on

AAA_HISTORY_START = date(2025, 10, 1)
AAA_PRICE = Decimal("105")


def aaa_close_on(day: date) -> Decimal:
    return Decimal(80) + Decimal("0.05") * (day - AAA_HISTORY_START).days


def pct_from(reference: Decimal) -> float:
    return float(((AAA_PRICE / reference - 1) * 100).quantize(Decimal("0.0001")))


@pytest.mark.usefixtures("profiles")
class TestLogos:
    def test_logo_is_served_with_caching_headers(self, api: TestClient, logo_png: bytes) -> None:
        response = api.get("/api/v1/companies/AAA/logo")

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert response.content == logo_png
        assert response.headers["etag"] == f'"{logo_etag(logo_png)}"'
        assert "max-age=86400" in response.headers["cache-control"]

    def test_unchanged_logo_returns_not_modified(self, api: TestClient) -> None:
        etag = api.get("/api/v1/companies/AAA/logo").headers["etag"]

        response = api.get("/api/v1/companies/AAA/logo", headers={"If-None-Match": etag})

        assert response.status_code == 304
        assert response.content == b""

    @pytest.mark.parametrize("symbol", ["BBB", "SPY", "ZZZZ", "$$$"])
    def test_missing_logos_return_404(self, api: TestClient, symbol: str) -> None:
        assert api.get(f"/api/v1/companies/{symbol}/logo").status_code == 404

    def test_rows_movers_and_detail_flag_logos(self, api: TestClient) -> None:
        rows = {r["symbol"]: r for r in api.get("/api/v1/companies").json()["items"]}
        movers = api.get("/api/v1/market/movers").json()
        detail = api.get("/api/v1/companies/AAA").json()

        assert (rows["AAA"]["has_logo"], rows["BBB"]["has_logo"]) == (True, False)
        assert [m["has_logo"] for m in movers["gainers"]] == [True, True]
        assert movers["losers"][0]["has_logo"] is False
        assert detail["has_logo"] is True


@pytest.mark.usefixtures("profiles")
class TestProfiles:
    def test_rows_include_market_cap(self, api: TestClient) -> None:
        rows = {r["symbol"]: r for r in api.get("/api/v1/companies").json()["items"]}

        assert rows["AAA"]["market_cap"] == 3e9

    def test_sort_by_market_cap(self, api: TestClient) -> None:
        response = api.get("/api/v1/companies", params={"sort": "market_cap", "order": "desc"})

        assert [r["symbol"] for r in response.json()["items"]] == ["DDD", "AAA", "CCC", "BBB"]

    def test_detail_includes_market_cap_and_website(self, api: TestClient) -> None:
        detail = api.get("/api/v1/companies/AAA").json()

        assert (detail["market_cap"], detail["website"]) == (3e9, "https://aaa.example/")


@pytest.mark.usefixtures("aaa_history")
def test_performance_compares_against_past_closes(api: TestClient) -> None:
    trading_day = date(2026, 11, 4)
    expected = {
        "1W": pct_from(aaa_close_on(trading_day - timedelta(days=7))),
        "1M": pct_from(aaa_close_on(trading_day - timedelta(days=30))),
        "YTD": pct_from(aaa_close_on(date(2025, 12, 31))),
        "1Y": pct_from(aaa_close_on(trading_day - timedelta(days=365))),
    }

    performance = api.get("/api/v1/companies/AAA").json()["performance"]

    assert [p["period"] for p in performance] == ["1W", "1M", "YTD", "1Y"]
    assert {p["period"]: p["change_pct"] for p in performance} == pytest.approx(expected)


@pytest.mark.usefixtures("aaa_history")
def test_52_week_range_includes_todays_price(api: TestClient) -> None:
    detail = api.get("/api/v1/companies/AAA").json()

    assert detail["range_52w"]["low"] == pytest.approx(float(aaa_close_on(date(2025, 11, 5))))
    assert detail["range_52w"]["high"] == pytest.approx(float(AAA_PRICE))


def test_performance_is_empty_without_history(api: TestClient) -> None:
    performance = api.get("/api/v1/companies/BBB").json()["performance"]

    assert all(p["change_pct"] is None for p in performance)


@pytest.mark.usefixtures("aaa_history", "spy_history")
def test_daily_compare_aligns_benchmark_by_trading_date(api: TestClient) -> None:
    chart = api.get("/api/v1/companies/AAA/chart", params={"range": "1M", "compare": True}).json()

    points, benchmark = chart["points"], chart["benchmark"]
    assert chart["benchmark_symbol"] == "SPY"
    assert len(benchmark) == len(points)
    for point, value in zip(points[:-1], benchmark[:-1], strict=True):
        assert value == float(spy_close_on(date.fromisoformat(point["ts"][:10])))
    assert (points[-1]["close"], benchmark[-1]) == (105.0, 700.0)


def test_intraday_compare_uses_latest_benchmark_bar(api: TestClient) -> None:
    chart = api.get("/api/v1/companies/AAA/chart", params={"range": "1D", "compare": True}).json()

    assert [p["close"] for p in chart["points"]] == [101, 102, 103, 105]
    assert chart["benchmark"] == [697, 699, 701, 700]


def test_chart_without_compare_has_no_benchmark(api: TestClient) -> None:
    chart = api.get("/api/v1/companies/AAA/chart", params={"range": "1D"}).json()

    assert (chart["benchmark"], chart["benchmark_symbol"]) == (None, None)


def test_breadth_counts_only_fresh_members(api: TestClient) -> None:
    breadth = api.get("/api/v1/market/breadth").json()

    assert (breadth["advancers"], breadth["decliners"], breadth["unchanged"]) == (2, 1, 0)
    assert breadth["as_of"] is not None


@pytest.mark.usefixtures("profiles")
def test_heatmap_groups_by_sector_weighted_by_market_cap(api: TestClient) -> None:
    sectors = api.get("/api/v1/market/heatmap").json()["sectors"]

    assert [s["sector"] for s in sectors] == ["Energy", "Utilities"]
    energy, utilities = sectors
    assert energy["market_cap"] == 5e9
    assert energy["change_pct"] == pytest.approx((3 * 5 + 2 * 1) / 5)
    assert [c["symbol"] for c in energy["companies"]] == ["AAA", "CCC"]
    assert [c["symbol"] for c in utilities["companies"]] == ["BBB"]


def test_heatmap_is_empty_without_market_caps(api: TestClient) -> None:
    assert api.get("/api/v1/market/heatmap").json()["sectors"] == []
