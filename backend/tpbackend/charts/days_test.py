import datetime
from zoneinfo import ZoneInfo

from tpbackend.charts.days import seconds_per_day

UTC = ZoneInfo("UTC")
STOCKHOLM = ZoneInfo("Europe/Stockholm")
HOUR = 3600


def test_within_one_day():
    end = datetime.datetime(2026, 3, 2, 12, tzinfo=UTC)
    assert seconds_per_day(end, 2 * HOUR, UTC) == {datetime.date(2026, 3, 2): 2 * HOUR}


def test_over_midnight():
    end = datetime.datetime(2026, 3, 2, 1, tzinfo=UTC)
    assert seconds_per_day(end, 3 * HOUR, UTC) == {
        datetime.date(2026, 3, 1): 2 * HOUR,
        datetime.date(2026, 3, 2): 1 * HOUR,
    }


def test_local_midnight():
    """23:30-00:30 UTC is 00:30-01:30 in Stockholm, all on the next day"""
    end = datetime.datetime(2026, 3, 2, 0, 30, tzinfo=UTC)
    assert seconds_per_day(end, HOUR, STOCKHOLM) == {datetime.date(2026, 3, 2): HOUR}
    assert seconds_per_day(end, HOUR, UTC) == {
        datetime.date(2026, 3, 1): HOUR // 2,
        datetime.date(2026, 3, 2): HOUR // 2,
    }


def test_dst_change():
    """clocks go forward in Stockholm on 2026-03-29, so 00:00-12:00 that day is 11 h"""
    end = datetime.datetime(2026, 3, 29, 12, tzinfo=STOCKHOLM)
    assert seconds_per_day(end, 36 * HOUR, STOCKHOLM) == {
        datetime.date(2026, 3, 27): 1 * HOUR,
        datetime.date(2026, 3, 28): 24 * HOUR,
        datetime.date(2026, 3, 29): 11 * HOUR,
    }
