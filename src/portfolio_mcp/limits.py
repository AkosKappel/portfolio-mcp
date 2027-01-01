"""Hourly and daily limits on job matches, which spend free-tier quota shared by every visitor.
nginx only stops bursts: its slowest rate still allows 1,440 requests a day."""

import ipaddress
import time
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

# A match makes 2 to 5 model requests, at most 12; Gemini's free tier allows 500 a day.
VISITOR_PER_HOUR, EVERYONE_PER_HOUR = 5, 30
VISITOR_PER_DAY, EVERYONE_PER_DAY = 20, 100
# Gemini's daily quota starts again at midnight here.
QUOTA_ZONE = ZoneInfo("America/Los_Angeles")


def network(address: str) -> str:
    """Whom a limit counts: an IPv6 visitor usually controls a whole /64, so all of it."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    if ip.version == 4:
        return str(ip)
    if ip.ipv4_mapped:
        return str(ip.ipv4_mapped)
    return str(ipaddress.ip_network((int(ip), 64), strict=False))


class MatchLimiter:
    """In memory, so the counts reset on restart and hold for one process only. Enough for one
    container; a shared store is the upgrade for more."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._matches: list[tuple[float, str]] = []

    def refuse(self, address: str) -> str | None:
        """Count a match, or say why it is refused."""
        now, visitor = self._clock(), network(address)
        hour_ago = now - 3600
        midnight = (
            datetime.fromtimestamp(now, QUOTA_ZONE)
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .timestamp()
        )
        # The daily limit for everyone also keeps this list short.
        self._matches = [m for m in self._matches if m[0] > min(hour_ago, midnight)]
        for since, per_visitor, for_everyone, retry in (
            (midnight, VISITOR_PER_DAY, EVERYONE_PER_DAY, "tomorrow"),
            (hour_ago, VISITOR_PER_HOUR, EVERYONE_PER_HOUR, "in an hour"),
        ):
            visitors = [who for at, who in self._matches if at > since]
            if visitors.count(visitor) >= per_visitor:
                return f"Too many job matches from your address. Try again {retry}."
            if len(visitors) >= for_everyone:
                return f"The free model quota for job matches is used up. Try again {retry}."
        self._matches.append((now, visitor))
        return None
