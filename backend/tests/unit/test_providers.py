from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest
import respx

from app.core.config import Settings
from app.models.enums import BarInterval
from app.services.http.client import ProviderHttpClient
from app.services.http.rate_limiter import RateLimiter
from app.services.providers import finnhub, twelvedata
from app.services.providers.base import NotEntitled, SymbolNotFound
from app.services.providers.finnhub import FinnhubProvider
from app.services.providers.registry import (
    ProviderConfigError,
    make_history_provider,
    make_quote_provider,
)
from app.services.providers.twelvedata import TwelveDataProvider
from tests.helpers import FakeClock, load_fixture


def make_http(name: str, base_url: str) -> ProviderHttpClient:
    clock = FakeClock()
    return ProviderHttpClient(
        name, base_url, RateLimiter(100, 60, clock=clock, sleep=clock.sleep), sleep=clock.sleep
    )


@pytest.fixture
def fh() -> Iterator[FinnhubProvider]:
    http = make_http("finnhub", finnhub.BASE_URL)
    yield FinnhubProvider(http)
    http.close()


@pytest.fixture
def td() -> Iterator[TwelveDataProvider]:
    http = make_http("twelvedata", twelvedata.BASE_URL)
    yield TwelveDataProvider(http)
    http.close()


@respx.mock
def test_finnhub_parses_quote(fh: FinnhubProvider) -> None:
    payload = load_fixture("finnhub_quote_spy.json")
    respx.get(f"{finnhub.BASE_URL}/quote", params={"symbol": "SPY"}).respond(200, json=payload)

    quote = fh.get_quote("SPY")

    assert quote.price == Decimal(str(payload["c"]))
    assert quote.change_pct == Decimal(str(payload["dp"]))
    assert quote.prev_close == Decimal(str(payload["pc"]))
    assert quote.as_of == datetime.fromtimestamp(payload["t"], tz=UTC)
    assert isinstance(quote.price, Decimal)


@respx.mock
def test_finnhub_unknown_symbol_returns_zeros(fh: FinnhubProvider) -> None:
    respx.get(f"{finnhub.BASE_URL}/quote").respond(200, json=load_fixture("finnhub_quote_unknown.json"))

    with pytest.raises(SymbolNotFound):
        fh.get_quote("ZZZZZ")


@respx.mock
def test_finnhub_error_in_200_body_is_not_entitled(fh: FinnhubProvider) -> None:
    route = respx.get(f"{finnhub.BASE_URL}/quote").respond(
        200, json=load_fixture("finnhub_quote_not_entitled.json")
    )

    with pytest.raises(NotEntitled):
        fh.get_quote("^GSPC")
    assert route.call_count == 1


@respx.mock
def test_twelvedata_parses_daily_bars_oldest_first(td: TwelveDataProvider) -> None:
    payload = load_fixture("twelvedata_daily_spy.json")
    respx.get(f"{twelvedata.BASE_URL}/time_series").respond(200, json=payload)

    bars = td.get_bars("SPY", BarInterval.DAILY, outputsize=3)

    assert len(bars) == len(payload["values"])
    assert [b.ts for b in bars] == sorted(b.ts for b in bars)
    newest = payload["values"][0]
    assert bars[-1].ts == datetime.fromisoformat(newest["datetime"]).replace(tzinfo=UTC)
    assert bars[-1].close == Decimal(newest["close"])
    assert bars[-1].volume == int(newest["volume"])


@respx.mock
def test_twelvedata_converts_intraday_times_to_utc(td: TwelveDataProvider) -> None:
    respx.get(f"{twelvedata.BASE_URL}/time_series").respond(
        200, json=load_fixture("twelvedata_5min_spy.json")
    )

    bars = td.get_bars("SPY", BarInterval.INTRADAY, outputsize=3)

    assert bars[-1].ts == datetime(2026, 11, 4, 17, 50, tzinfo=UTC)
    assert bars[-1].ts - bars[-2].ts == (bars[1].ts - bars[0].ts)


@respx.mock
def test_twelvedata_sends_interval_and_caps_outputsize(td: TwelveDataProvider) -> None:
    route = respx.get(f"{twelvedata.BASE_URL}/time_series").respond(
        200, json={"meta": {}, "values": [], "status": "ok"}
    )

    td.get_bars("AAPL", BarInterval.DAILY, outputsize=99_999)

    params = route.calls.last.request.url.params
    assert (params["symbol"], params["interval"], params["outputsize"]) == ("AAPL", "1day", "5000")


@respx.mock
def test_twelvedata_unknown_symbol(td: TwelveDataProvider) -> None:
    respx.get(f"{twelvedata.BASE_URL}/time_series").respond(404, json=load_fixture("twelvedata_unknown.json"))

    with pytest.raises(SymbolNotFound):
        td.get_bars("ZZZZZ", BarInterval.DAILY, outputsize=1)


@respx.mock
def test_twelvedata_rate_limit_in_body_is_retried(td: TwelveDataProvider) -> None:
    route = respx.get(f"{twelvedata.BASE_URL}/time_series").mock(
        side_effect=[
            httpx.Response(200, json={"code": 429, "message": "out of credits", "status": "error"}),
            httpx.Response(200, json=load_fixture("twelvedata_daily_spy.json")),
        ]
    )

    assert td.get_bars("SPY", BarInterval.DAILY, outputsize=3)
    assert route.call_count == 2


def test_registry_builds_configured_providers() -> None:
    settings = Settings(finnhub_api_key="fk", twelvedata_api_key="tk")

    assert make_quote_provider(settings).name == "finnhub"
    assert make_history_provider(settings).name == "twelvedata"


def test_registry_builds_demo_providers_without_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services.providers import registry

    settings = Settings(
        quote_provider="demo",
        history_provider="demo",
        profile_provider="demo",
        finnhub_api_key="",
        twelvedata_api_key="",
    )
    cached = (registry.get_quote_provider, registry.get_history_provider, registry.get_profile_provider)
    monkeypatch.setattr(registry, "get_settings", lambda: settings)
    for function in cached:
        function.cache_clear()
    try:
        provider = registry.get_quote_provider()
        assert provider.name == "demo"
        assert provider is registry.get_history_provider() is registry.get_profile_provider()
        assert make_quote_provider(settings) is provider
    finally:
        for function in cached:
            function.cache_clear()


def test_registry_rejects_unknown_provider() -> None:
    with pytest.raises(ProviderConfigError, match="not supported"):
        make_quote_provider(Settings(quote_provider="bloomberg", finnhub_api_key="fk"))


def test_registry_requires_api_key() -> None:
    with pytest.raises(ProviderConfigError, match="FINNHUB_API_KEY"):
        make_quote_provider(Settings(finnhub_api_key=""))


@respx.mock
def test_registry_sends_auth_headers() -> None:
    settings = Settings(finnhub_api_key="fk", twelvedata_api_key="tk")
    fh_route = respx.get(f"{finnhub.BASE_URL}/quote").respond(
        200, json=load_fixture("finnhub_quote_spy.json")
    )
    td_route = respx.get(f"{twelvedata.BASE_URL}/time_series").respond(
        200, json=load_fixture("twelvedata_daily_spy.json")
    )

    make_quote_provider(settings).get_quote("SPY")
    make_history_provider(settings).get_bars("SPY", BarInterval.DAILY, 3)

    assert fh_route.calls.last.request.headers["X-Finnhub-Token"] == "fk"
    assert td_route.calls.last.request.headers["Authorization"] == "apikey tk"
    assert "fk" not in str(fh_route.calls.last.request.url)


@respx.mock
def test_finnhub_profile_market_cap_is_converted_to_dollars(fh: FinnhubProvider) -> None:
    payload = load_fixture("finnhub_profile_aapl.json")
    respx.get(f"{finnhub.BASE_URL}/stock/profile2", params={"symbol": "AAPL"}).respond(200, json=payload)

    profile = fh.get_profile("AAPL")

    millions = Decimal(str(payload["marketCapitalization"]))
    assert profile.market_cap == (millions * 1_000_000).quantize(Decimal("0.01"))
    assert profile.market_cap > Decimal("1e12")
    assert (profile.website, profile.industry, profile.logo_url) == (
        payload["weburl"],
        payload["finnhubIndustry"],
        payload["logo"],
    )


@respx.mock
def test_finnhub_unknown_profile_comes_back_empty(fh: FinnhubProvider) -> None:
    respx.get(f"{finnhub.BASE_URL}/stock/profile2").respond(
        200, json=load_fixture("finnhub_profile_unknown.json")
    )

    with pytest.raises(SymbolNotFound):
        fh.get_profile("ZZZZZ")


def test_quotes_and_profiles_share_one_rate_limiter(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services.providers import registry

    cached = (
        registry.shared_http_client,
        registry.get_quote_provider,
        registry.get_profile_provider,
        registry.get_history_provider,
    )
    monkeypatch.setattr(
        registry, "get_settings", lambda: Settings(finnhub_api_key="fk", twelvedata_api_key="tk")
    )
    for function in cached:
        function.cache_clear()
    try:
        assert registry.get_quote_provider().http is registry.get_profile_provider().http
        assert registry.get_history_provider().http is not registry.get_quote_provider().http
    finally:
        for function in cached:
            function.cache_clear()
