import logging
import ssl
import time
from collections.abc import Callable
from functools import lru_cache
from typing import Any

import certifi
import httpx
from tenacity import (
    RetryCallState,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.services.http.rate_limiter import RateLimiter
from app.services.providers.base import (
    AuthError,
    NotEntitled,
    ProviderError,
    RateLimited,
    TransientProviderError,
)

log = logging.getLogger(__name__)

BodyCheck = Callable[[Any], None]

DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)
MAX_RETRY_WAIT = 60.0


@lru_cache
def shared_ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context(cafile=certifi.where())


def _parse_retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None


class ProviderHttpClient:
    def __init__(
        self,
        provider: str,
        base_url: str,
        limiter: RateLimiter,
        headers: dict[str, str] | None = None,
        max_attempts: int = 4,
        sleep: Callable[[float], None] = time.sleep,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.provider = provider
        self.limiter = limiter
        self.max_attempts = max_attempts
        self._sleep = sleep
        self._backoff = wait_exponential_jitter(initial=1, max=30, jitter=1)
        self._client = httpx.Client(
            base_url=base_url,
            headers=headers,
            timeout=DEFAULT_TIMEOUT,
            verify=shared_ssl_context(),
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def get_json(self, path: str, params: dict[str, Any], check: BodyCheck | None = None) -> Any:
        retrying = Retrying(
            retry=retry_if_exception_type(TransientProviderError),
            stop=stop_after_attempt(self.max_attempts),
            wait=self._wait,
            sleep=self._sleep,
            before_sleep=self._log_retry,
            reraise=True,
        )
        return retrying(self._send, path, params, check)

    def _send(self, path: str, params: dict[str, Any], check: BodyCheck | None) -> Any:
        self.limiter.acquire()
        try:
            response = self._client.get(path, params=params)
        except httpx.TransportError as exc:
            raise TransientProviderError(f"{self.provider}: network error: {exc}") from exc

        status = response.status_code
        if status == 429:
            retry_after = _parse_retry_after(response.headers.get("Retry-After"))
            if retry_after is None:
                retry_after = self.limiter.period
            raise RateLimited(f"{self.provider}: HTTP 429", retry_after=retry_after)
        if status == 401:
            raise AuthError(f"{self.provider}: HTTP 401 on {path}")
        if status == 403:
            raise NotEntitled(f"{self.provider}: HTTP 403 on {path}")
        if status >= 500:
            raise TransientProviderError(f"{self.provider}: HTTP {status} on {path}")

        try:
            body = response.json()
        except ValueError as exc:
            raise ProviderError(f"{self.provider}: invalid JSON from {path}") from exc
        if check is not None:
            check(body)
        return body

    def _wait(self, state: RetryCallState) -> float:
        exc = state.outcome.exception() if state.outcome else None
        backoff = self._backoff(state)
        if isinstance(exc, RateLimited) and exc.retry_after is not None:
            backoff = max(backoff, exc.retry_after)
        wait = min(backoff, MAX_RETRY_WAIT)
        if isinstance(exc, RateLimited):
            self.limiter.pause(wait)
        return wait

    def _log_retry(self, state: RetryCallState) -> None:
        exc = state.outcome.exception() if state.outcome else None
        delay = state.next_action.sleep if state.next_action else 0
        log.warning(
            "%s attempt %d failed (%s); retrying in %.1fs",
            self.provider,
            state.attempt_number,
            exc,
            delay,
        )
