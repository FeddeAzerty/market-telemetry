import pytest
from fastapi.testclient import TestClient


def symbols(response) -> list[str]:
    return [row["symbol"] for row in response.json()["items"]]


def test_lists_members_only_sorted_by_symbol(api: TestClient) -> None:
    response = api.get("/api/v1/companies")

    assert response.status_code == 200
    assert symbols(response) == ["AAA", "BBB", "CCC", "DDD"]
    assert response.json()["total"] == 4


def test_rows_carry_price_change_and_staleness(api: TestClient) -> None:
    rows = {r["symbol"]: r for r in api.get("/api/v1/companies").json()["items"]}

    assert rows["AAA"]["price"] == 105.0 and rows["AAA"]["change_pct"] == 5.0
    assert rows["AAA"]["is_stale"] is False
    assert rows["DDD"]["is_stale"] is True


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"search": "aaa"}, ["AAA"]),
        ({"search": "oil"}, ["CCC"]),
        ({"search": "a"}, ["AAA", "BBB", "CCC", "DDD"]),
        ({"search": "%"}, []),
        ({"search": "_"}, []),
        ({"sector": "Energy"}, ["AAA", "CCC"]),
        ({"sector": "Energy", "search": "charlie"}, ["CCC"]),
    ],
)
def test_search_and_sector_filters(api: TestClient, params: dict, expected: list[str]) -> None:
    assert symbols(api.get("/api/v1/companies", params=params)) == expected


def test_exact_ticker_match_ranks_first(api: TestClient) -> None:
    response = api.get("/api/v1/companies", params={"search": "ccc", "sort": "name"})

    assert symbols(response)[0] == "CCC"


@pytest.mark.parametrize(
    ("sort", "order", "expected"),
    [
        ("change_pct", "desc", ["DDD", "AAA", "CCC", "BBB"]),
        ("change_pct", "asc", ["BBB", "CCC", "AAA", "DDD"]),
        ("price", "desc", ["DDD", "AAA", "BBB", "CCC"]),
        ("name", "asc", ["AAA", "BBB", "CCC", "DDD"]),
        ("sector", "asc", ["AAA", "CCC", "DDD", "BBB"]),
    ],
)
def test_sorting(api: TestClient, sort: str, order: str, expected: list[str]) -> None:
    assert symbols(api.get("/api/v1/companies", params={"sort": sort, "order": order})) == expected


def test_pagination(api: TestClient) -> None:
    page2 = api.get("/api/v1/companies", params={"page_size": 3, "page": 2}).json()

    assert [r["symbol"] for r in page2["items"]] == ["DDD"]
    assert (page2["total"], page2["page"], page2["page_size"]) == (4, 2, 3)


@pytest.mark.parametrize(
    "params",
    [{"sort": "volume"}, {"order": "up"}, {"page": 0}, {"page_size": 101}, {"search": "x" * 51}],
)
def test_rejects_invalid_query_params(api: TestClient, params: dict) -> None:
    assert api.get("/api/v1/companies", params=params).status_code == 422


def test_sectors(api: TestClient) -> None:
    assert api.get("/api/v1/companies/sectors").json() == ["Energy", "Information Technology", "Utilities"]


def test_company_detail(api: TestClient) -> None:
    body = api.get("/api/v1/companies/AAA").json()

    assert (body["symbol"], body["name"], body["sector"], body["sub_industry"]) == (
        "AAA",
        "Alpha Energy",
        "Energy",
        "Oil",
    )
    assert body["quote"]["price"] == 105.0


def test_company_lookup_is_case_insensitive(api: TestClient) -> None:
    assert api.get("/api/v1/companies/aaa").json()["symbol"] == "AAA"


@pytest.mark.parametrize("symbol", ["ZZZZ", "SPY", "$$$"])
def test_unknown_or_non_member_symbols_404(api: TestClient, symbol: str) -> None:
    response = api.get(f"/api/v1/companies/{symbol}")

    assert response.status_code == 404
    assert "Unknown symbol" in response.json()["detail"]


def test_company_intraday_chart_uses_snapshots(api: TestClient) -> None:
    body = api.get("/api/v1/companies/AAA/chart", params={"range": "1D"}).json()

    assert [p["close"] for p in body["points"]] == [101, 102, 103, 105]
    assert body["interval"] == "sampled"


@pytest.mark.usefixtures("aaa_history")
@pytest.mark.parametrize(("range_", "expected_points"), [("1M", 31), ("1Y", 366)])
def test_company_daily_charts_append_live_price(api: TestClient, range_: str, expected_points: int) -> None:
    body = api.get("/api/v1/companies/AAA/chart", params={"range": range_}).json()

    assert len(body["points"]) == expected_points
    assert body["points"][-1]["close"] == 105.0
    assert body["interval"] == "1day"
    assert body["baseline"] == body["points"][0]["close"]
    assert body["change"] == pytest.approx(105.0 - body["baseline"])


def test_chart_for_stale_company_has_no_live_point(api: TestClient) -> None:
    body = api.get("/api/v1/companies/DDD/chart", params={"range": "1D"}).json()

    assert body["points"] == []
    assert body["baseline"] is None and body["change"] is None
