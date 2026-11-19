from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO

import httpx
import pytest
import respx
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CompanyProfile, FetchRun, Instrument
from app.services.http.images import ImageFetcher
from app.services.http.rate_limiter import RateLimiter
from app.services.ingestion.profiles import (
    LOGO_SIZE,
    logo_etag,
    refresh_profiles,
    shrink_logo,
)
from app.services.ingestion.runs import SessionFactory
from app.services.ingestion.seed import Constituent, seed_instruments
from app.services.providers.base import ProfileData, ProviderError, SymbolNotFound
from tests.helpers import FakeClock, FakeImages, FakeProfileProvider, png_bytes

NOW = datetime(2026, 11, 19, 6, 0, tzinfo=UTC)
LOGO_URL = "https://logos.example/AAA.png"


def profile(symbol: str, logo_url: str | None = LOGO_URL, market_cap: str = "2500000000") -> ProfileData:
    return ProfileData(
        symbol=symbol,
        market_cap=Decimal(market_cap),
        website=f"https://{symbol.lower()}.example/",
        industry="Energy",
        logo_url=logo_url,
    )


@pytest.fixture
def seeded(db: Session) -> dict[str, int]:
    seed_instruments(db, [Constituent(s, f"{s} Inc", "Energy", "Oil") for s in ("AAA", "BBB")])
    return {i.symbol: i.id for i in db.scalars(select(Instrument))}


def stored(db: Session, instrument_id: int) -> CompanyProfile:
    row = db.get(CompanyProfile, instrument_id)
    db.refresh(row)
    return row


def test_shrink_logo_fits_within_the_logo_size() -> None:
    small = shrink_logo(png_bytes((600, 300)))

    with Image.open(BytesIO(small)) as image:
        assert image.format == "PNG"
        assert max(image.size) == LOGO_SIZE
        assert image.size == (LOGO_SIZE, LOGO_SIZE // 2)


def test_shrink_logo_rejects_non_images() -> None:
    with pytest.raises(ValueError):
        shrink_logo(b"<html>not an image</html>")


def test_logo_etag_is_stable_and_content_based() -> None:
    assert logo_etag(b"abc") == logo_etag(b"abc")
    assert logo_etag(b"abc") != logo_etag(b"abd")
    assert len(logo_etag(b"abc")) == 16


def test_refresh_stores_profile_and_shrunken_logo(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeProfileProvider({"AAA": profile("AAA"), "BBB": profile("BBB", logo_url=None)})
    images = FakeImages({LOGO_URL: png_bytes()})

    stats = refresh_profiles(session_factory, provider, images, now=NOW)

    assert (stats.ok, stats.failed) == (2, 0)
    aaa = stored(db, seeded["AAA"])
    assert aaa.market_cap == Decimal("2500000000")
    assert (aaa.website, aaa.industry, aaa.logo_source_url) == ("https://aaa.example/", "Energy", LOGO_URL)
    assert aaa.logo_etag == logo_etag(aaa.logo)
    with Image.open(BytesIO(aaa.logo)) as image:
        assert max(image.size) == LOGO_SIZE
    bbb = stored(db, seeded["BBB"])
    assert (bbb.logo, bbb.logo_etag) == (None, None)
    assert "SPY" not in provider.calls


def test_profiles_are_not_refetched_within_a_week(
    session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeProfileProvider({s: profile(s) for s in ("AAA", "BBB")})
    images = FakeImages({LOGO_URL: png_bytes()})
    refresh_profiles(session_factory, provider, images, now=NOW)

    refresh_profiles(session_factory, provider, images, now=NOW + timedelta(days=6))
    assert len(provider.calls) == 2

    refresh_profiles(session_factory, provider, images, now=NOW + timedelta(days=8))
    assert len(provider.calls) == 4


def test_unchanged_logo_url_is_not_downloaded_again(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeProfileProvider({"AAA": profile("AAA")})
    images = FakeImages({LOGO_URL: png_bytes()})
    refresh_profiles(session_factory, provider, images, now=NOW, symbols=["AAA"])
    etag = stored(db, seeded["AAA"]).logo_etag

    refresh_profiles(session_factory, provider, images, now=NOW + timedelta(days=8), symbols=["AAA"])

    assert images.calls == [LOGO_URL]
    assert stored(db, seeded["AAA"]).logo_etag == etag


def test_changed_logo_url_downloads_the_new_logo(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    new_url = "https://logos.example/AAA-new.png"
    refresh_profiles(
        session_factory,
        FakeProfileProvider({"AAA": profile("AAA")}),
        FakeImages({LOGO_URL: png_bytes()}),
        now=NOW,
        symbols=["AAA"],
    )
    images = FakeImages({new_url: png_bytes(color=(200, 0, 0, 255))})

    refresh_profiles(
        session_factory,
        FakeProfileProvider({"AAA": profile("AAA", logo_url=new_url)}),
        images,
        now=NOW + timedelta(days=8),
        symbols=["AAA"],
    )

    assert images.calls == [new_url]
    assert stored(db, seeded["AAA"]).logo_source_url == new_url


def test_failed_logo_download_keeps_the_previous_logo(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    refresh_profiles(
        session_factory,
        FakeProfileProvider({"AAA": profile("AAA")}),
        FakeImages({LOGO_URL: png_bytes()}),
        now=NOW,
        symbols=["AAA"],
    )
    old_etag = stored(db, seeded["AAA"]).logo_etag
    new_url = "https://logos.example/AAA-new.png"

    stats = refresh_profiles(
        session_factory,
        FakeProfileProvider({"AAA": profile("AAA", logo_url=new_url, market_cap="9")}),
        FakeImages({new_url: ProviderError("HTTP 500")}),
        now=NOW + timedelta(days=8),
        symbols=["AAA"],
    )

    row = stored(db, seeded["AAA"])
    assert stats.ok == 1
    assert (row.logo_etag, row.logo_source_url, row.market_cap) == (old_etag, LOGO_URL, Decimal("9"))


def test_unknown_symbol_is_recorded_so_it_is_not_retried_daily(
    db: Session, session_factory: SessionFactory, seeded: dict[str, int]
) -> None:
    provider = FakeProfileProvider({"AAA": SymbolNotFound("gone"), "BBB": profile("BBB", logo_url=None)})

    stats = refresh_profiles(session_factory, provider, FakeImages(), now=NOW)
    refresh_profiles(session_factory, provider, FakeImages(), now=NOW + timedelta(days=1))

    assert (stats.ok, stats.failed) == (1, 1)
    assert provider.calls == ["AAA", "BBB"]
    assert stored(db, seeded["AAA"]).market_cap is None
    run = db.scalars(select(FetchRun).where(FetchRun.job_name == "profiles").order_by(FetchRun.id)).first()
    assert "AAA: gone" in run.error_summary


@pytest.fixture
def fetcher() -> ImageFetcher:
    clock = FakeClock()
    images = ImageFetcher(limiter=RateLimiter(100, 1, clock=clock, sleep=clock.sleep))
    yield images
    images.close()


@respx.mock
def test_image_fetcher_returns_image_bytes(fetcher: ImageFetcher) -> None:
    respx.get(LOGO_URL).respond(200, content=b"PNGDATA", headers={"content-type": "image/png"})

    assert fetcher.fetch(LOGO_URL) == b"PNGDATA"


@respx.mock
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(404),
        httpx.Response(200, content=b"<html>", headers={"content-type": "text/html"}),
        httpx.Response(200, content=b"x" * 2_000_001, headers={"content-type": "image/png"}),
    ],
    ids=["not-found", "not-an-image", "too-large"],
)
def test_image_fetcher_rejects_bad_responses(fetcher: ImageFetcher, response: httpx.Response) -> None:
    respx.get(LOGO_URL).mock(return_value=response)

    with pytest.raises(ProviderError):
        fetcher.fetch(LOGO_URL)


def test_image_fetcher_refuses_plain_http(fetcher: ImageFetcher) -> None:
    with pytest.raises(ProviderError, match="non-HTTPS"):
        fetcher.fetch("http://logos.example/AAA.png")
