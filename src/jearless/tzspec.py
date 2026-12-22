"""Timezone resolution for the time-granular views (task tooling/107).

The recorded times are UTC — git/forge clocks. The DISPLAY converts:
'local' follows the computer's zone, 'UTC' pins the recorded frame,
'UTC+03'/'UTC-05:30' pin fixed offsets, IANA names ('Europe/Moscow') ride
zoneinfo (stdlib — no new dependencies). An unknown spec is a loud error:
a view never silently guesses the frame it renders in. The honesty frame
stays — the blocks are event marks as recorded; converting the display
frame never turns them into worked-hours.
"""

import re
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jearless.errors import JearlessError

_OFFSET_RE = re.compile(r"^(?:UTC)?([+-])(\d{1,2})(?::?(\d{2}))?$", re.IGNORECASE)


def resolve(spec: str):
    """The tzinfo for a display-timezone spec: local | UTC | UTC+03 |
    Europe/Moscow. A loud error on anything else."""
    text = (spec or "").strip()
    if text.lower() in ("local", "system"):
        return datetime.now().astimezone().tzinfo
    if text.upper() == "UTC":
        return UTC
    m = _OFFSET_RE.match(text)
    if m:
        delta = timedelta(hours=int(m.group(2)), minutes=int(m.group(3) or 0))
        if m.group(1) == "-":
            delta = -delta
        if abs(delta) > timedelta(hours=14):
            raise JearlessError(f"tz offset out of range: {text}")
        return timezone(delta)
    try:
        return ZoneInfo(text)
    except (ZoneInfoNotFoundError, ValueError):
        raise JearlessError(
            f"tz {text!r} is unknown — try 'local', 'UTC', 'UTC+03' "
            "or an IANA name ('Europe/Moscow')"
        ) from None


def to_zone(naive_utc: datetime, tz) -> datetime:
    """A naive recorded UTC timestamp -> the wall time in the target zone
    (naive again: the rendering works on wall-clock fields)."""
    if naive_utc.tzinfo is None:
        naive_utc = naive_utc.replace(tzinfo=UTC)
    return naive_utc.astimezone(tz).replace(tzinfo=None)
