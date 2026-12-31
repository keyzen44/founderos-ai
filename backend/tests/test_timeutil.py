import datetime as dt

import pytest

from app.core.errors import ValidationError
from app.services.calendar.timeutil import add_months, local_day_bounds, occurrences, parse_local, to_local_wall

UTC = dt.timezone.utc


def test_wall_clock_is_converted_to_utc_in_the_named_zone():
    assert parse_local("2027-01-10T09:00", "Asia/Kolkata", "x") == dt.datetime(2027, 1, 10, 3, 30, tzinfo=UTC)


def test_offset_in_input_is_respected():
    assert parse_local("2027-01-10T09:00+00:00", "Asia/Kolkata", "x") == dt.datetime(2027, 1, 10, 9, 0, tzinfo=UTC)


def test_bad_input_and_unknown_zone_are_validation_errors():
    with pytest.raises(ValidationError):
        parse_local("next tuesday", "Asia/Kolkata", "x")
    with pytest.raises(ValidationError):
        parse_local("2027-01-10T09:00", "Mars/Olympus", "x")


def test_month_addition_clamps_to_month_end():
    assert add_months(dt.datetime(2027, 1, 31, 9), 1).day == 28
    assert add_months(dt.datetime(2028, 1, 31, 9), 1).day == 29
    assert add_months(dt.datetime(2027, 11, 15, 9), 3).month == 2


def test_none_recurrence_only_returns_overlapping_event():
    s, e = dt.datetime(2027, 1, 10, 3, 30, tzinfo=UTC), dt.datetime(2027, 1, 10, 4, 30, tzinfo=UTC)
    assert occurrences(s, e, "Asia/Kolkata", "none", None, s, e + dt.timedelta(hours=1)) == [(s, e)]
    assert occurrences(s, e, "Asia/Kolkata", "none", None, e, e + dt.timedelta(hours=1)) == []


def test_daily_series_respects_until_and_window():
    s, e = dt.datetime(2027, 1, 10, 3, 30, tzinfo=UTC), dt.datetime(2027, 1, 10, 4, 30, tzinfo=UTC)
    days = occurrences(s, e, "Asia/Kolkata", "daily", dt.date(2027, 1, 14), s, s + dt.timedelta(days=30))
    assert len(days) == 5
    later = occurrences(s, e, "Asia/Kolkata", "daily", None, dt.datetime(2027, 1, 20, tzinfo=UTC), dt.datetime(2027, 1, 22, tzinfo=UTC))
    assert [o[0].day for o in later] == [20, 21]


def test_weekly_series_keeps_local_time_across_daylight_saving():
    # Amsterdam switches to CEST on 2027-03-28. 09:00 local must stay 09:00 local.
    s = parse_local("2027-03-22T09:00", "Europe/Amsterdam", "x")
    e = s + dt.timedelta(hours=1)
    occ = occurrences(s, e, "Europe/Amsterdam", "weekly", None, s, s + dt.timedelta(days=20))
    assert [to_local_wall(o[0], "Europe/Amsterdam") for o in occ] == ["2027-03-22T09:00", "2027-03-29T09:00", "2027-04-05T09:00"]
    assert occ[0][0].hour == 8 and occ[1][0].hour == 7  # UTC offset changed


def test_monthly_series_on_the_31st_lands_on_month_end():
    s = parse_local("2027-01-31T09:00", "Asia/Kolkata", "x")
    occ = occurrences(s, s + dt.timedelta(hours=1), "Asia/Kolkata", "monthly", None, s, s + dt.timedelta(days=75))
    assert [to_local_wall(o[0], "Asia/Kolkata")[:10] for o in occ] == ["2027-01-31", "2027-02-28", "2027-03-31"]


def test_day_bounds_follow_the_local_zone_not_utc():
    now = dt.datetime(2027, 1, 10, 20, 0, tzinfo=UTC)  # 01:30 on 11 Jan in Kolkata
    start, end = local_day_bounds(now, "Asia/Kolkata")
    assert start == dt.datetime(2027, 1, 10, 18, 30, tzinfo=UTC)
    assert end - start == dt.timedelta(days=1)
