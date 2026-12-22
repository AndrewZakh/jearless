from datetime import UTC, datetime, timedelta, timezone

import pytest

from jearless import tzspec
from jearless.errors import JearlessError


def test_resolve_utc_and_offsets():
    assert tzspec.resolve("UTC") is UTC
    assert tzspec.resolve("utc") is UTC
    assert tzspec.resolve("UTC+03").utcoffset(None) == timedelta(hours=3)
    assert tzspec.resolve("UTC+3").utcoffset(None) == timedelta(hours=3)
    assert tzspec.resolve("UTC+03:30").utcoffset(None) == timedelta(hours=3, minutes=30)
    assert tzspec.resolve("UTC-05:30").utcoffset(None) == -timedelta(hours=5, minutes=30)


def test_resolve_local_returns_a_zone():
    assert tzspec.resolve("local") is not None


def test_resolve_iana_name():
    moscow = tzspec.resolve("Europe/Moscow")
    naive = datetime(2026, 12, 10, 8, 12)
    wall = tzspec.to_zone(naive, moscow)
    assert (wall - naive).total_seconds() == 3 * 3600  # MSK = UTC+3


def test_unknown_spec_is_a_loud_error():
    with pytest.raises(JearlessError, match="is unknown"):
        tzspec.resolve("Mars/Olympus")


def test_out_of_range_offset_is_a_loud_error():
    with pytest.raises(JearlessError, match="out of range"):
        tzspec.resolve("UTC+15")


def test_to_zone_converts_recorded_utc_to_the_wall_time():
    """The recorded frame is UTC; the display frame is the wall time in the
    target zone — naive in, naive out, the day may shift with it."""
    naive_utc = datetime(2026, 12, 10, 23, 30)
    msk = timezone(timedelta(hours=3))
    wall = tzspec.to_zone(naive_utc, msk)
    assert wall == datetime(2026, 12, 11, 2, 30)  # +3: the day moved with the frame
