from collections.abc import Iterator

import httpx
import pytest
import respx

from app.services.http.client import MAX_RETRY_WAIT, ProviderHttpClient
from app.services.http.rate_limiter import RateLimiter
from app.services.providers.base import (
    AuthError,
    NotEntitled,
    ProviderError,
    RateLimited,
    TransientProviderError,
)
from tests.helpers import FakeClock

BASE = "https://api.example.test"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def client(clock: FakeClock) -> Iterator[ProviderHttpClient]:
    limiter = RateLimiter(100, 60, clock=clock, sleep=clock.sleep)
    http = ProviderHttpClient("example", BASE, limiter, sleep=clock.sleep)
    yield http
    http.close()


@respx.mock
def test_returns_json_on_success(client: ProviderHttpClient) -> None:
    respx.get(f"{BASE}/thing").respond(200, json={"ok": True})

    assert client.get_json("/thing", {}) == {"ok": True}


@respx.mock
def test_retries_server_errors_with_backoff(client: ProviderHttpClient, clock: FakeClock) -> None:
    route = respx.get(f"{BASE}/thing").mock(
        side_effect=[httpx.Response(503), httpx.Response(502), httpx.Response(200, json={"ok": 1})]
    )

    assert client.get_json("/thing", {}) == {"ok": 1}
    assert route.call_count == 3
    assert len(clock.sleeps) == 2
    assert 1 <= clock.sleeps[0] <= 2
    assert 2 <= clock.sleeps[1] <= 3


@respx.mock
def test_gives_up_after_max_attempts(client: ProviderHttpClient) -> None:
    route = respx.get(f"{BASE}/thing").respond(500)

    with pytest.raises(TransientProviderError):
        client.get_json("/thing", {})
    assert route.call_count == 4


@respx.mock
def test_retries_network_errors(client: ProviderHttpClient) -> None:
    respx.get(f"{BASE}/thing").mock(
        side_effect=[httpx.ConnectTimeout("slow"), httpx.Response(200, json={"ok": 1})]
    )

    assert client.get_json("/thing", {}) == {"ok": 1}


@respx.mock
def test_honours_retry_after_on_429(client: ProviderHttpClient, clock: FakeClock) -> None:
    respx.get(f"{BASE}/thing").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "20"}),
            httpx.Response(200, json={"ok": 1}),
        ]
    )

    assert client.get_json("/thing", {}) == {"ok": 1}
    assert sum(clock.sleeps) == pytest.approx(20, abs=1e-6)


@respx.mock
def test_429_pauses_the_shared_limiter(client: ProviderHttpClient, clock: FakeClock) -> None:
    respx.get(f"{BASE}/thing").mock(
        side_effect=[httpx.Response(429, headers={"Retry-After": "30"}), httpx.Response(200, json={})]
    )
    start = clock.now

    client.get_json("/thing", {})

    assert clock.now - start >= 30


@respx.mock
def test_retry_wait_is_capped(client: ProviderHttpClient, clock: FakeClock) -> None:
    respx.get(f"{BASE}/thing").mock(
        side_effect=[httpx.Response(429, headers={"Retry-After": "3600"}), httpx.Response(200, json={})]
    )

    client.get_json("/thing", {})

    assert sum(clock.sleeps) == pytest.approx(MAX_RETRY_WAIT, abs=1e-6)


@respx.mock
@pytest.mark.parametrize(("status", "error"), [(401, AuthError), (403, NotEntitled)])
def test_auth_errors_are_not_retried(client: ProviderHttpClient, status: int, error: type[Exception]) -> None:
    route = respx.get(f"{BASE}/thing").respond(status)

    with pytest.raises(error):
        client.get_json("/thing", {})
    assert route.call_count == 1


@respx.mock
def test_invalid_json_is_a_provider_error(client: ProviderHttpClient) -> None:
    respx.get(f"{BASE}/thing").respond(200, text="<html>oops</html>")

    with pytest.raises(ProviderError):
        client.get_json("/thing", {})


@respx.mock
def test_body_check_runs_inside_the_retry_loop(client: ProviderHttpClient) -> None:
    route = respx.get(f"{BASE}/thing").mock(
        side_effect=[httpx.Response(200, json={"limited": True}), httpx.Response(200, json={"ok": 1})]
    )

    def check(body: dict) -> None:
        if body.get("limited"):
            raise RateLimited("body says slow down", retry_after=1)

    assert client.get_json("/thing", {}, check=check) == {"ok": 1}
    assert route.call_count == 2


@respx.mock
def test_429_without_retry_after_waits_a_full_rate_window(
    client: ProviderHttpClient, clock: FakeClock
) -> None:
    respx.get(f"{BASE}/thing").mock(side_effect=[httpx.Response(429), httpx.Response(200, json={})])
    start = clock.now

    client.get_json("/thing", {})

    assert clock.now - start == pytest.approx(client.limiter.period)
