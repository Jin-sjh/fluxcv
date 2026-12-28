"""Unit tests for the in-process auth rate limiters."""

from app.services.rate_limit import LoginLockoutLimiter, SlidingWindowLimiter


class FakeClock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_login_lockout_after_threshold_and_expiry():
    clock = FakeClock()
    limiter = LoginLockoutLimiter(clock=clock)

    assert limiter.retry_after("alice") == 0
    for _ in range(4):
        assert limiter.record_failure(
            "alice", max_failures=5, window_seconds=900, lockout_seconds=900
        ) == 0
    assert limiter.retry_after("alice") == 0

    retry = limiter.record_failure(
        "alice", max_failures=5, window_seconds=900, lockout_seconds=900
    )
    assert retry == 900
    assert limiter.retry_after("alice") == 900

    clock.now += 899.2
    assert limiter.retry_after("alice") == 1

    clock.now += 1.0
    assert limiter.retry_after("alice") == 0
    # After the lock expires, failures start a fresh window.
    assert limiter.record_failure(
        "alice", max_failures=5, window_seconds=900, lockout_seconds=900
    ) == 0


def test_login_failures_expire_and_reset():
    clock = FakeClock()
    limiter = LoginLockoutLimiter(clock=clock)

    for _ in range(4):
        limiter.record_failure("alice", 5, 900, 900)
    clock.now += 901
    # The old four failures are outside the window, so one new failure is not a lock.
    assert limiter.record_failure("alice", 5, 900, 900) == 0
    assert limiter.retry_after("alice") == 0

    for _ in range(4):
        limiter.record_failure("alice", 5, 900, 900)
    assert limiter.retry_after("alice") > 0

    limiter.reset("alice")
    assert limiter.retry_after("alice") == 0
    assert limiter.record_failure("alice", 5, 900, 900) == 0


def test_login_lockout_keys_are_isolated():
    clock = FakeClock()
    limiter = LoginLockoutLimiter(clock=clock)

    for _ in range(5):
        limiter.record_failure("ip-a:alice", 5, 900, 900)
    assert limiter.retry_after("ip-a:alice") > 0
    assert limiter.retry_after("ip-b:alice") == 0
    assert limiter.retry_after("ip-a:bob") == 0


def test_sliding_window_acquire_limit_and_retry_after():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(clock=clock)

    for index in range(3):
        clock.now += 10
        assert limiter.acquire("ip-a", limit=3, window_seconds=60) == 0
    # Third event at 1030; the first (at 1010) expires at 1070.
    assert limiter.acquire("ip-a", limit=3, window_seconds=60) == 40
    clock.now += 39
    assert limiter.acquire("ip-a", limit=3, window_seconds=60) == 1
    clock.now += 1
    assert limiter.acquire("ip-a", limit=3, window_seconds=60) == 0
    assert limiter.acquire("ip-b", limit=3, window_seconds=60) == 0


def test_sliding_window_reset_and_clear():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(clock=clock)
    for _ in range(2):
        assert limiter.acquire("ip-a", limit=2, window_seconds=60) == 0
    assert limiter.acquire("ip-a", limit=2, window_seconds=60) >= 0
    limiter.reset("ip-a")
    assert limiter.acquire("ip-a", limit=2, window_seconds=60) == 0
    limiter.clear()
    entries = getattr(limiter, "_events")
    assert entries == {}


def test_sliding_window_purges_expired_keys():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(clock=clock)
    assert limiter.acquire("ip-old", limit=3, window_seconds=60) == 0
    clock.now += 61
    # A request from another key triggers the lazy purge of "ip-old".
    assert limiter.acquire("ip-new", limit=3, window_seconds=60) == 0
    assert list(getattr(limiter, "_events")) == ["ip-new"]


def test_sliding_window_non_positive_limit_does_not_crash():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(clock=clock)
    # Defensive clamp: a bad runtime override behaves like limit=1, never IndexError.
    assert limiter.acquire("ip-a", limit=0, window_seconds=60) == 0
    assert limiter.acquire("ip-a", limit=0, window_seconds=60) > 0


def test_login_limiter_purges_expired_keys_when_other_keys_record():
    clock = FakeClock()
    limiter = LoginLockoutLimiter(clock=clock, prune_interval_seconds=60)
    limiter.record_failure("ip-old:alice", 5, 900, 900)
    clock.now += 901
    limiter.record_failure("ip-new:alice", 5, 900, 900)
    state = getattr(limiter, "_state")
    assert "ip-old:alice" not in state
    assert "ip-new:alice" in state


def test_login_limiter_bounds_entry_count():
    clock = FakeClock()
    limiter = LoginLockoutLimiter(clock=clock, max_entries=2, prune_interval_seconds=0)
    for index in range(5):
        clock.now += 1
        limiter.record_failure(f"random-{index}", 5, 900, 900)
    state = getattr(limiter, "_state")
    assert len(state) <= 2
    # The newest entries are retained.
    assert "random-4" in state and "random-0" not in state
