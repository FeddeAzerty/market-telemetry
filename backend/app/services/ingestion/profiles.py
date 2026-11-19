import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import NamedTuple, Protocol

from PIL import Image, UnidentifiedImageError
from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import CompanyProfile, Instrument
from app.services.ingestion.runs import RunStats, SessionFactory, StopCheck, never_stop, track_run
from app.services.providers.base import AuthError, ProfileData, ProfileProvider, ProviderError

PROFILE_MAX_AGE = timedelta(days=7)
LOGO_SIZE = 128
COMMIT_EVERY = 25


class ImageSource(Protocol):
    def fetch(self, url: str) -> bytes: ...


class ProfileTarget(NamedTuple):
    instrument_id: int
    symbol: str
    logo_source_url: str | None
    has_logo: bool


def shrink_logo(data: bytes, size: int = LOGO_SIZE) -> bytes:
    try:
        with Image.open(BytesIO(data)) as image:
            image = image.convert("RGBA")
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            out = BytesIO()
            image.save(out, format="PNG", optimize=True)
            return out.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"not a readable image: {exc}") from exc


def logo_etag(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def select_profile_targets(
    session: Session, now: datetime, symbols: Sequence[str] | None = None
) -> list[ProfileTarget]:
    stmt = (
        select(
            Instrument.id,
            Instrument.symbol,
            CompanyProfile.logo_source_url,
            CompanyProfile.logo_etag.is_not(None),
        )
        .outerjoin(CompanyProfile, CompanyProfile.instrument_id == Instrument.id)
        .where(
            Instrument.is_sp500_member.is_(True),
            or_(
                CompanyProfile.instrument_id.is_(None),
                CompanyProfile.fetched_at < now - PROFILE_MAX_AGE,
            ),
        )
        .order_by(CompanyProfile.fetched_at.asc().nulls_first(), Instrument.symbol)
    )
    if symbols:
        stmt = stmt.where(Instrument.symbol.in_(symbols))
    return [ProfileTarget(*row) for row in session.execute(stmt)]


def upsert_profile(
    session: Session,
    instrument_id: int,
    profile: ProfileData | None,
    now: datetime,
    logo: bytes | None = None,
    keep_logo: bool = False,
) -> None:
    values: dict[str, object] = {
        "market_cap": profile.market_cap if profile else None,
        "website": profile.website if profile else None,
        "industry": profile.industry if profile else None,
        "fetched_at": now,
    }
    if not keep_logo:
        values |= {
            "logo": logo,
            "logo_source_url": profile.logo_url if profile and logo else None,
            "logo_etag": logo_etag(logo) if logo else None,
        }
    stmt = insert(CompanyProfile).values(instrument_id=instrument_id, **values)
    session.execute(stmt.on_conflict_do_update(index_elements=[CompanyProfile.instrument_id], set_=values))


def refresh_profiles(
    session_factory: SessionFactory,
    provider: ProfileProvider,
    images: ImageSource,
    now: datetime | None = None,
    symbols: Sequence[str] | None = None,
    should_stop: StopCheck = never_stop,
) -> RunStats:
    now = now or datetime.now(UTC)
    with session_factory() as session:
        targets = select_profile_targets(session, now, symbols)

    with track_run(session_factory, "profiles") as stats, session_factory() as session:
        for count, target in enumerate(targets, start=1):
            if should_stop():
                break
            try:
                profile = provider.get_profile(target.symbol)
            except AuthError:
                raise
            except ProviderError as exc:
                upsert_profile(session, target.instrument_id, None, now)
                stats.failure(target.symbol, exc)
                continue

            if not profile.logo_url:
                upsert_profile(session, target.instrument_id, profile, now)
            elif target.has_logo and profile.logo_url == target.logo_source_url:
                upsert_profile(session, target.instrument_id, profile, now, keep_logo=True)
            else:
                try:
                    logo = shrink_logo(images.fetch(profile.logo_url))
                except (ProviderError, ValueError):
                    upsert_profile(session, target.instrument_id, profile, now, keep_logo=target.has_logo)
                else:
                    upsert_profile(session, target.instrument_id, profile, now, logo=logo)
            stats.success()

            if count % COMMIT_EVERY == 0:
                session.commit()
                stats.checkpoint()
        session.commit()
    return stats
