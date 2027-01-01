from datetime import datetime

import pytest

from portfolio_mcp.limits import (
    EVERYONE_PER_DAY,
    EVERYONE_PER_HOUR,
    QUOTA_ZONE,
    VISITOR_PER_DAY,
    VISITOR_PER_HOUR,
    MatchLimiter,
    network,
)


class Clock:
    def __init__(self, start: datetime) -> None:
        self.now = start.timestamp()

    def __call__(self) -> float:
        return self.now


def at_midnight() -> Clock:
    return Clock(datetime(2027, 1, 1, tzinfo=QUOTA_ZONE))


def allowed(limiter: MatchLimiter, clock: Clock, count: int, every: float, address: str) -> int:
    """How many of `count` matches, one `every` so many seconds, are let through."""
    passed = 0
    for n in range(count):
        clock.now += every
        passed += limiter.refuse(address.format(n)) is None
    return passed


def test_one_visitor_per_hour() -> None:
    clock = at_midnight()
    limiter = MatchLimiter(clock)
    assert allowed(limiter, clock, 10, 1, "192.0.2.1") == VISITOR_PER_HOUR
    assert "your address" in limiter.refuse("192.0.2.1")
    assert limiter.refuse("192.0.2.2") is None
    clock.now += 3600
    assert limiter.refuse("192.0.2.1") is None


def test_one_visitor_per_day() -> None:
    clock = at_midnight()
    assert allowed(MatchLimiter(clock), clock, 80, 900, "192.0.2.1") == VISITOR_PER_DAY


def test_everyone_per_hour_and_day() -> None:
    clock = at_midnight()
    assert allowed(MatchLimiter(clock), clock, 200, 1, "192.0.2.{}") == EVERYONE_PER_HOUR
    clock = at_midnight()
    assert allowed(MatchLimiter(clock), clock, 200, 300, "192.0.2.{}") == EVERYONE_PER_DAY


# 08:00 UTC in winter, 07:00 in summer.
@pytest.mark.parametrize("month", [1, 7])
def test_the_day_ends_at_midnight_pacific(month: int) -> None:
    clock = Clock(datetime(2027, month, 1, 0, 0, tzinfo=QUOTA_ZONE))
    limiter = MatchLimiter(clock)
    allowed(limiter, clock, 80, 900, "192.0.2.1")
    clock.now = datetime(2027, month, 1, 23, 59, tzinfo=QUOTA_ZONE).timestamp()
    assert "tomorrow" in limiter.refuse("192.0.2.1")
    clock.now += 120
    assert limiter.refuse("192.0.2.1") is None


def test_ipv6_counts_the_network() -> None:
    assert network("2001:db8:1:2::1") == network("2001:db8:1:2:ffff::9")
    assert network("2001:db8:1:2::1") != network("2001:db8:1:3::1")
    assert network("::ffff:192.0.2.1") == network("192.0.2.1") == "192.0.2.1"
    assert network("unknown") == "unknown"
