from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from app.core.config import Settings, get_settings
from app.services.http.client import ProviderHttpClient
from app.services.http.rate_limiter import RateLimiter
from app.services.providers import finnhub, twelvedata
from app.services.providers.base import HistoryProvider, ProfileProvider, QuoteProvider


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
PROFILE_PROVIDERS = {"finnhub": finnhub.FinnhubProvider}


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


def _choose(setting: str, value: str, options: dict[str, type]) -> str:
    name = value.lower()
    if name not in options:
        raise ProviderConfigError(f"{setting}={name!r} is not supported; choose from {sorted(options)}")
    return name


def make_quote_provider(settings: Settings, http: ProviderHttpClient | None = None) -> QuoteProvider:
    name = _choose("QUOTE_PROVIDER", settings.quote_provider, QUOTE_PROVIDERS)
    return QUOTE_PROVIDERS[name](http or build_http_client(name, settings))


def make_history_provider(settings: Settings, http: ProviderHttpClient | None = None) -> HistoryProvider:
    name = _choose("HISTORY_PROVIDER", settings.history_provider, HISTORY_PROVIDERS)
    return HISTORY_PROVIDERS[name](http or build_http_client(name, settings))


def make_profile_provider(settings: Settings, http: ProviderHttpClient | None = None) -> ProfileProvider:
    name = _choose("PROFILE_PROVIDER", settings.profile_provider, PROFILE_PROVIDERS)
    return PROFILE_PROVIDERS[name](http or build_http_client(name, settings))


@lru_cache
def shared_http_client(name: str) -> ProviderHttpClient:
    return build_http_client(name, get_settings())


@lru_cache
def get_quote_provider() -> QuoteProvider:
    settings = get_settings()
    return make_quote_provider(settings, shared_http_client(settings.quote_provider.lower()))


@lru_cache
def get_history_provider() -> HistoryProvider:
    settings = get_settings()
    return make_history_provider(settings, shared_http_client(settings.history_provider.lower()))


@lru_cache
def get_profile_provider() -> ProfileProvider:
    settings = get_settings()
    return make_profile_provider(settings, shared_http_client(settings.profile_provider.lower()))
