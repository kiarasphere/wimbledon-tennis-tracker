from __future__ import annotations

from app.rate_limit import SlidingWindowRateLimiter


def test_allows_burst_up_to_per_second_limit() -> None:
    clock = {"t": 0.0}
    sleeps: list[float] = []

    limiter = SlidingWindowRateLimiter(
        max_per_second=3,
        max_per_minute=30,
        clock=lambda: clock["t"],
        sleeper=lambda s: sleeps.append(s) or clock.__setitem__("t", clock["t"] + s),
    )

    for _ in range(3):
        budget = limiter.acquire()
        assert budget.retry_after_seconds == 0.0

    assert limiter.budget().remaining_per_second == 0
    # Fourth call must wait for the 1s window to roll.
    limiter.acquire()
    assert sleeps
    assert sleeps[0] >= 0.99


def test_enforces_per_minute_cap() -> None:
    clock = {"t": 0.0}
    sleeps: list[float] = []

    limiter = SlidingWindowRateLimiter(
        max_per_second=100,
        max_per_minute=5,
        clock=lambda: clock["t"],
        sleeper=lambda s: sleeps.append(s) or clock.__setitem__("t", clock["t"] + s),
    )

    for i in range(5):
        limiter.acquire()
        clock["t"] += 0.01

    limiter.acquire()
    assert sleeps
    assert sleeps[0] >= 59.0
