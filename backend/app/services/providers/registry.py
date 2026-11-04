from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from app.core.config import Settings, get_settings
from app.services.http.client import ProviderHttpClient
from app.services.http.rate_limiter import RateLimiter
from app.services.providers import finnhub, twelvedata
from app.services.providers.base import HistoryProvider, QuoteProvider


class ProviderConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class ProviderSpec:
    base_url: str
    max_calls: int
    period: float
    key_setting: str
    auth_header: Callable[[str], dict[str, str]]


SPECS = {
    "finnhub": ProviderSpec(
        base_url=finnhub.BASE_URL,
        max_calls=55,
        period=60.0,
        key_setting="finnhub_api_key",
        auth_header=lambda key: {"X-Finnhub-Token": key},
    ),
    "twelvedata": ProviderSpec(
        base_url=twelvedata.BASE_URL,
        max_calls=7,
        period=60.0,
        key_setting="twelvedata_api_key",
        auth_header=lambda key: {"Authorization": f"apikey {key}"},
    ),
}

QUOTE_PROVIDERS = {"finnhub": finnhub.FinnhubProvider}
HISTORY_PROVIDERS = {"twelvedata": twelvedata.TwelveDataProvider}


def build_http_client(name: str, settings: Settings) -> ProviderHttpClient:
    spec = SPECS.get(name)
    if spec is None:
        raise ProviderConfigError(f"Unknown provider: {name!r}")
    key = getattr(settings, spec.key_setting)
    if not key:
        raise ProviderConfigError(f"{spec.key_setting.upper()} is not set in .env")
    return ProviderHttpClient(
        provider=name,
        base_url=spec.base_url,
        limiter=RateLimiter(spec.max_calls, spec.period),
        headers=spec.auth_header(key),
    )


def make_quote_provider(settings: Settings) -> QuoteProvider:
    name = settings.quote_provider.lower()
    if name not in QUOTE_PROVIDERS:
        raise ProviderConfigError(
            f"QUOTE_PROVIDER={name!r} is not supported; choose from {sorted(QUOTE_PROVIDERS)}"
        )
    return QUOTE_PROVIDERS[name](build_http_client(name, settings))


def make_history_provider(settings: Settings) -> HistoryProvider:
    name = settings.history_provider.lower()
    if name not in HISTORY_PROVIDERS:
        raise ProviderConfigError(
            f"HISTORY_PROVIDER={name!r} is not supported; choose from {sorted(HISTORY_PROVIDERS)}"
        )
    return HISTORY_PROVIDERS[name](build_http_client(name, settings))


@lru_cache
def get_quote_provider() -> QuoteProvider:
    return make_quote_provider(get_settings())


@lru_cache
def get_history_provider() -> HistoryProvider:
    return make_history_provider(get_settings())
