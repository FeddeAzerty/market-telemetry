import httpx

from app.services.http.client import DEFAULT_TIMEOUT, shared_ssl_context
from app.services.http.rate_limiter import RateLimiter
from app.services.providers.base import ProviderError, TransientProviderError

MAX_IMAGE_BYTES = 2_000_000


class ImageFetcher:
    def __init__(
        self,
        limiter: RateLimiter | None = None,
        transport: httpx.BaseTransport | None = None,
        max_bytes: int = MAX_IMAGE_BYTES,
    ) -> None:
        self.limiter = limiter or RateLimiter(5, 1.0)
        self.max_bytes = max_bytes
        self._client = httpx.Client(
            timeout=DEFAULT_TIMEOUT,
            verify=shared_ssl_context(),
            follow_redirects=True,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def fetch(self, url: str) -> bytes:
        if not url.startswith("https://"):
            raise ProviderError(f"image: refusing non-HTTPS URL {url}")
        self.limiter.acquire()
        try:
            response = self._client.get(url)
        except httpx.TransportError as exc:
            raise TransientProviderError(f"image: network error for {url}: {exc}") from exc

        if response.status_code != 200:
            raise ProviderError(f"image: HTTP {response.status_code} for {url}")
        if not response.headers.get("content-type", "").startswith("image/"):
            raise ProviderError(f"image: not an image at {url}")
        if len(response.content) > self.max_bytes:
            raise ProviderError(f"image: larger than {self.max_bytes} bytes at {url}")
        return response.content
