"""Sliding-window rate limiter for external API calls (3/s and 30/min)."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class RateLimitBudget:
    """Remaining capacity exposed so callers/UI can show backoff state."""

    remaining_per_second: int
    remaining_per_minute: int
    retry_after_seconds: float


class SlidingWindowRateLimiter:
    """Serialize callers and delay until both per-second and per-minute budgets allow."""

    def __init__(
        self,
        *,
        max_per_second: int = 3,
        max_per_minute: int = 30,
        clock: Callable[[], float] | None = None,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        if max_per_second < 1 or max_per_minute < 1:
            raise ValueError("rate limits must be >= 1")
        self.max_per_second = max_per_second
        self.max_per_minute = max_per_minute
        self._clock = clock or time.monotonic
        self._sleep = sleeper or time.sleep
        self._lock = threading.Lock()
        self._second_window: deque[float] = deque()
        self._minute_window: deque[float] = deque()

    def _prune(self, now: float) -> None:
        second_cutoff = now - 1.0
        minute_cutoff = now - 60.0
        while self._second_window and self._second_window[0] <= second_cutoff:
            self._second_window.popleft()
        while self._minute_window and self._minute_window[0] <= minute_cutoff:
            self._minute_window.popleft()

    def budget(self) -> RateLimitBudget:
        with self._lock:
            now = self._clock()
            self._prune(now)
            retry_after = 0.0
            if len(self._second_window) >= self.max_per_second:
                retry_after = max(retry_after, 1.0 - (now - self._second_window[0]))
            if len(self._minute_window) >= self.max_per_minute:
                retry_after = max(retry_after, 60.0 - (now - self._minute_window[0]))
            return RateLimitBudget(
                remaining_per_second=max(0, self.max_per_second - len(self._second_window)),
                remaining_per_minute=max(0, self.max_per_minute - len(self._minute_window)),
                retry_after_seconds=max(0.0, retry_after),
            )

    def acquire(self) -> RateLimitBudget:
        """Block until a request slot is available, then consume one."""
        while True:
            with self._lock:
                now = self._clock()
                self._prune(now)
                if (
                    len(self._second_window) < self.max_per_second
                    and len(self._minute_window) < self.max_per_minute
                ):
                    self._second_window.append(now)
                    self._minute_window.append(now)
                    return RateLimitBudget(
                        remaining_per_second=self.max_per_second - len(self._second_window),
                        remaining_per_minute=self.max_per_minute - len(self._minute_window),
                        retry_after_seconds=0.0,
                    )

                wait_s = 0.05
                if len(self._second_window) >= self.max_per_second:
                    wait_s = max(wait_s, 1.0 - (now - self._second_window[0]))
                if len(self._minute_window) >= self.max_per_minute:
                    wait_s = max(wait_s, 60.0 - (now - self._minute_window[0]))

            self._sleep(wait_s)
