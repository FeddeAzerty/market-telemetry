import threading
import time

import pytest

from app.services.http.rate_limiter import RateLimiter
from tests.helpers import FakeClock


def make_limiter(max_calls: int = 3, period: float = 60.0) -> tuple[RateLimiter, FakeClock]:
    clock = FakeClock()
    return RateLimiter(max_calls, period, clock=clock, sleep=clock.sleep), clock


def test_allows_calls_up_to_the_limit_without_waiting() -> None:
    limiter, clock = make_limiter(max_calls=3)

    for _ in range(3):
        limiter.acquire()

    assert clock.sleeps == []


def test_waits_until_the_oldest_call_leaves_the_window() -> None:
    limiter, clock = make_limiter(max_calls=3, period=60)
    limiter.acquire()
    clock.advance(10)
    limiter.acquire()
    limiter.acquire()

    waited = limiter.acquire()

    assert waited == pytest.approx(50)
    assert clock.sleeps == [pytest.approx(50)]


def test_window_slides_so_old_calls_stop_counting() -> None:
    limiter, clock = make_limiter(max_calls=2, period=60)
    limiter.acquire()
    limiter.acquire()
    clock.advance(61)

    assert limiter.acquire() == 0


def test_pause_blocks_the_next_call_for_the_given_time() -> None:
    limiter, clock = make_limiter(max_calls=5, period=60)

    limiter.pause(15)
    waited = limiter.acquire()

    assert waited == pytest.approx(15)


def test_pause_longer_than_the_period() -> None:
    limiter, clock = make_limiter(max_calls=5, period=10)

    limiter.pause(25)

    assert limiter.acquire() == pytest.approx(25)


@pytest.mark.parametrize(("max_calls", "period"), [(0, 60), (5, 0)])
def test_rejects_invalid_configuration(max_calls: int, period: float) -> None:
    with pytest.raises(ValueError):
        RateLimiter(max_calls, period)


def test_is_safe_across_threads() -> None:
    limiter = RateLimiter(max_calls=3, period=0.3)
    stamps: list[float] = []
    lock = threading.Lock()

    def worker() -> None:
        limiter.acquire()
        with lock:
            stamps.append(time.monotonic())

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    stamps.sort()
    assert len(stamps) == 6
    assert stamps[3] - stamps[0] >= 0.29
