"""The schedule engine: periods, instance dates, due instances, expiry and DST."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.data_models.habit import HabitTemplate, Period
from app.schedule import at_local, due_instances, instance_dates, is_expired, local_zone, period_of

LONDON = ZoneInfo("Europe/London")


def tpl(period: str, on=(), create_at: str = "00:30") -> HabitTemplate:
    return HabitTemplate.from_dict(
        {"version": 1, "id": "h", "name": "H", "schedule": {"period": period, "on": list(on), "create_at": create_at}}
    )


def ldn(y, m, d, hh=12, mm=0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=LONDON)


# --------------------------------------------------------------------------- #
# period_of
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "period, day, week_starts_on, key, start, end",
    [
        (Period.DAY, date(2026, 12, 18), "mon", "2026-12-18", date(2026, 12, 18), date(2026, 12, 19)),
        (Period.DAY, date(2028, 2, 29), "mon", "2028-02-29", date(2028, 2, 29), date(2028, 3, 1)),
        # 2026-12-18 is a Friday
        (Period.WEEK, date(2026, 12, 18), "mon", "2026-W51", date(2026, 12, 14), date(2026, 12, 21)),
        (Period.WEEK, date(2026, 12, 14), "mon", "2026-W51", date(2026, 12, 14), date(2026, 12, 21)),
        (Period.WEEK, date(2026, 12, 20), "mon", "2026-W51", date(2026, 12, 14), date(2026, 12, 21)),
        # Sunday-start weeks are keyed by the ISO week of the Monday inside them
        (Period.WEEK, date(2026, 12, 18), "sun", "2026-W51", date(2026, 12, 13), date(2026, 12, 20)),
        (Period.WEEK, date(2026, 12, 20), "sun", "2026-W52", date(2026, 12, 20), date(2026, 12, 27)),
        # ISO weeks around New Year: 2026-12-31 (Thu) and 2027-01-01 (Fri) are 2026-W53
        (Period.WEEK, date(2027, 1, 1), "mon", "2026-W53", date(2026, 12, 28), date(2027, 1, 4)),
        (Period.WEEK, date(2027, 1, 4), "mon", "2027-W01", date(2027, 1, 4), date(2027, 1, 11)),
        # 2024-12-30 (Mon) belongs to 2025-W01
        (Period.WEEK, date(2024, 12, 31), "mon", "2025-W01", date(2024, 12, 30), date(2025, 1, 6)),
        (Period.MONTH, date(2026, 12, 18), "mon", "2026-12", date(2026, 12, 1), date(2027, 1, 1)),
        (Period.MONTH, date(2026, 2, 28), "mon", "2026-02", date(2026, 2, 1), date(2026, 3, 1)),
        (Period.QUARTER, date(2026, 12, 18), "mon", "2026-Q4", date(2026, 10, 1), date(2027, 1, 1)),
        (Period.QUARTER, date(2026, 1, 1), "mon", "2026-Q1", date(2026, 1, 1), date(2026, 4, 1)),
        (Period.QUARTER, date(2026, 6, 30), "mon", "2026-Q2", date(2026, 4, 1), date(2026, 7, 1)),
        (Period.YEAR, date(2026, 12, 18), "mon", "2026", date(2026, 1, 1), date(2027, 1, 1)),
    ],
)
def test_period_of(period, day, week_starts_on, key, start, end):
    span = period_of(period, day, week_starts_on)
    assert (span.key, span.start, span.end) == (key, start, end)


def test_every_day_of_a_period_maps_to_the_same_span():
    for period in Period:
        span = period_of(period, date(2026, 11, 15), "wed")
        d = span.start
        while d < span.end:
            assert period_of(period, d, "wed") == span
            d += timedelta(days=1)
        assert period_of(period, span.end, "wed").start == span.end


# --------------------------------------------------------------------------- #
# instance_dates
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "period, on, day, week_starts_on, expected",
    [
        ("day", [], date(2026, 12, 18), "mon", [date(2026, 12, 18)]),
        ("week", [], date(2026, 12, 18), "mon", [date(2026, 12, 14)]),
        ("week", ["mon", "thu"], date(2026, 12, 18), "mon", [date(2026, 12, 14), date(2026, 12, 17)]),
        # sunday-start week 13-19 Dec: mon = 14th, sun = 13th
        ("week", ["mon", "sun"], date(2026, 12, 18), "sun", [date(2026, 12, 14), date(2026, 12, 13)]),
        ("month", [], date(2026, 12, 18), "mon", [date(2026, 12, 1)]),
        ("month", [1, 15, -1], date(2026, 12, 18), "mon", [date(2026, 12, 1), date(2026, 12, 15), date(2026, 12, 31)]),
        # 31st in short months falls on the last day; 30 and -1 can coincide
        ("month", [31], date(2026, 4, 2), "mon", [date(2026, 4, 30)]),
        ("month", [30, 31, -1], date(2026, 2, 2), "mon", [date(2026, 2, 28)] * 3),
        ("month", [29], date(2028, 2, 2), "mon", [date(2028, 2, 29)]),
        ("quarter", [], date(2026, 12, 18), "mon", [date(2026, 10, 1)]),
        ("quarter", ["m1-15", "m3-01"], date(2026, 12, 18), "mon", [date(2026, 10, 15), date(2026, 12, 1)]),
        ("quarter", ["m2-31"], date(2026, 1, 5), "mon", [date(2026, 2, 28)]),
        ("year", [], date(2026, 12, 18), "mon", [date(2026, 1, 1)]),
        ("year", ["03-21", "12-25"], date(2026, 6, 1), "mon", [date(2026, 3, 21), date(2026, 12, 25)]),
        # Feb 29 → Feb 28 outside leap years
        ("year", ["02-29"], date(2026, 6, 1), "mon", [date(2026, 2, 28)]),
        ("year", ["02-29"], date(2028, 6, 1), "mon", [date(2028, 2, 29)]),
    ],
)
def test_instance_dates(period, on, day, week_starts_on, expected):
    t = tpl(period, on)
    span = period_of(t.schedule.period, day, week_starts_on)
    got = instance_dates(t, span, week_starts_on)
    assert [i for i, _ in got] == list(range(len(expected)))
    assert [d for _, d in got] == expected


# --------------------------------------------------------------------------- #
# due_instances
# --------------------------------------------------------------------------- #


def keys(dues):
    return [(d.period_key, d.instance) for d in dues]


def test_daily_before_and_after_create_at():
    t = tpl("day", create_at="00:30")
    # 00:10 on the 18th: the 18th's task isn't created yet; the 17th's is still live
    assert keys(due_instances(t, ldn(2026, 12, 18, 0, 10), tz=LONDON)) == [("2026-12-17", 0)]
    # 00:30 exactly: the 17th's has expired, the 18th's exists
    assert keys(due_instances(t, ldn(2026, 12, 18, 0, 30), tz=LONDON)) == [("2026-12-18", 0)]


def test_daily_due_fields():
    (d,) = due_instances(tpl("day", create_at="06:15"), ldn(2026, 12, 18, 9), tz=LONDON)
    assert d.created_for == date(2026, 12, 18)
    assert d.created_at == ldn(2026, 12, 18, 6, 15)
    assert d.expires_at == ldn(2026, 12, 19, 6, 15)


def test_weekly_instances_appear_on_their_own_dates():
    t = tpl("week", ["mon", "thu"], create_at="06:00")
    assert keys(due_instances(t, ldn(2026, 12, 15), tz=LONDON)) == [("2026-W51", 0)]  # Tue
    assert keys(due_instances(t, ldn(2026, 12, 17, 5), tz=LONDON)) == [("2026-W51", 0)]  # Thu, before 06:00
    assert keys(due_instances(t, ldn(2026, 12, 17, 7), tz=LONDON)) == [("2026-W51", 0), ("2026-W51", 1)]


def test_weekly_instances_expire_at_the_next_week_start():
    t = tpl("week", ["thu"], create_at="06:00")
    (d,) = due_instances(t, ldn(2026, 12, 17, 7), tz=LONDON)
    assert d.expires_at == ldn(2026, 12, 21, 6, 0)
    # Monday 21st at 05:00: still live; at 06:00 gone (and Thursday not yet here)
    assert keys(due_instances(t, ldn(2026, 12, 21, 5), tz=LONDON)) == [("2026-W51", 0)]
    assert due_instances(t, ldn(2026, 12, 21, 6), tz=LONDON) == []


def test_quarterly_twice():
    t = tpl("quarter", ["m1-15", "m3-01"])
    assert due_instances(t, ldn(2026, 10, 10), tz=LONDON) == []
    assert keys(due_instances(t, ldn(2026, 11, 1), tz=LONDON)) == [("2026-Q4", 0)]
    assert keys(due_instances(t, ldn(2026, 12, 18), tz=LONDON)) == [("2026-Q4", 0), ("2026-Q4", 1)]


def test_monthly_without_on_is_due_from_the_first():
    t = tpl("month", create_at="09:00")
    (d,) = due_instances(t, ldn(2026, 12, 18), tz=LONDON)
    assert (d.period_key, d.created_for) == ("2026-12", date(2026, 12, 1))
    assert d.expires_at == ldn(2027, 1, 1, 9, 0)


def test_yearly_across_new_year():
    t = tpl("year", ["12-31"], create_at="00:00")
    assert keys(due_instances(t, ldn(2026, 12, 31, 1), tz=LONDON)) == [("2026", 0)]
    assert due_instances(t, ldn(2027, 1, 1, 1), tz=LONDON) == []


def test_catch_up_with_since():
    t = tpl("day", create_at="00:30")
    now = ldn(2026, 12, 18, 9)
    since = ldn(2026, 12, 15, 0)
    got = due_instances(t, now, since=since, tz=LONDON)
    assert keys(got) == [("2026-12-15", 0), ("2026-12-16", 0), ("2026-12-17", 0), ("2026-12-18", 0)]
    assert [is_expired(d.expires_at, now) for d in got] == [True, True, True, False]


def test_since_is_inclusive_and_doesnt_go_back_further():
    t = tpl("day", create_at="00:30")
    got = due_instances(t, ldn(2026, 12, 18, 9), since=ldn(2026, 12, 16, 0, 30), tz=LONDON)
    assert keys(got)[0] == ("2026-12-16", 0)


def test_since_in_the_future_gives_only_live():
    t = tpl("day")
    assert keys(due_instances(t, ldn(2026, 12, 18), since=ldn(2026, 12, 25), tz=LONDON)) == [("2026-12-18", 0)]


def test_catch_up_across_weeks():
    t = tpl("week", ["mon", "fri"], create_at="06:00")
    got = due_instances(t, ldn(2026, 12, 22), since=ldn(2026, 12, 1), tz=LONDON)
    # Mon 30 Nov 06:00 is before `since`, so W49 only has its Friday
    assert keys(got) == [
        ("2026-W49", 1), ("2026-W50", 0), ("2026-W50", 1), ("2026-W51", 0), ("2026-W51", 1), ("2026-W52", 0),
    ]


def test_naive_datetimes_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        due_instances(tpl("day"), datetime(2026, 12, 18, 9))
    with pytest.raises(ValueError, match="timezone-aware"):
        due_instances(tpl("day"), ldn(2026, 12, 18), since=datetime(2026, 12, 1))


def test_now_in_another_zone_is_converted():
    t = tpl("day", create_at="00:30")
    # 23:45 UTC on 17 Dec is 23:45 in London (GMT) → still the 17th's task
    now = datetime(2026, 12, 17, 23, 45, tzinfo=UTC)
    assert keys(due_instances(t, now, tz=LONDON)) == [("2026-12-17", 0)]
    # in Tokyo it's already 08:45 on the 18th
    assert keys(due_instances(t, now, tz=ZoneInfo("Asia/Tokyo"))) == [("2026-12-18", 0)]


# --------------------------------------------------------------------------- #
# DST (UK: clocks go forward 2026-03-29 01:00 GMT, back 2026-10-25 02:00 BST)
# --------------------------------------------------------------------------- #


def test_create_at_in_the_spring_gap_happens_an_hour_later_on_the_clock():
    created = at_local(date(2026, 3, 29), time(1, 30), LONDON)
    assert created == datetime(2026, 3, 29, 1, 30, tzinfo=UTC)
    local = created.astimezone(LONDON)
    assert (local.hour, local.minute) == (2, 30)


def test_daily_across_spring_forward_is_23_hours():
    t = tpl("day", create_at="00:30")
    (d,) = due_instances(t, ldn(2026, 3, 29, 12), tz=LONDON)
    assert d.created_for == date(2026, 3, 29)
    assert d.expires_at - d.created_at == timedelta(hours=23)


def test_daily_across_fall_back_is_25_hours():
    t = tpl("day", create_at="00:30")
    (d,) = due_instances(t, ldn(2026, 10, 25, 12), tz=LONDON)
    assert d.expires_at - d.created_at == timedelta(hours=25)


def test_create_at_in_the_repeated_hour_happens_first_time_round():
    created = at_local(date(2026, 10, 25), time(1, 30), LONDON)
    assert created.astimezone(UTC) == datetime(2026, 10, 25, 0, 30, tzinfo=UTC)  # 01:30 BST


def test_gap_day_task_is_due_once():
    t = tpl("day", create_at="01:30")
    got = due_instances(t, ldn(2026, 3, 30, 12), since=ldn(2026, 3, 28, 0, 0), tz=LONDON)
    assert keys(got) == [("2026-03-28", 0), ("2026-03-29", 0), ("2026-03-30", 0)]


# --------------------------------------------------------------------------- #
# Misc
# --------------------------------------------------------------------------- #


def test_is_expired():
    exp = ldn(2026, 12, 19, 0, 30)
    assert not is_expired(exp, ldn(2026, 12, 19, 0, 29))
    assert is_expired(exp, ldn(2026, 12, 19, 0, 30))


def test_local_zone(monkeypatch):
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    assert local_zone() == ZoneInfo("Asia/Tokyo")
    monkeypatch.setenv("TZ", "Not/AZone")
    assert local_zone() == ZoneInfo("UTC")
    monkeypatch.delenv("TZ")
    assert isinstance(local_zone(), ZoneInfo)


# --------------------------------------------------------------------------- #
# next_due
# --------------------------------------------------------------------------- #


def test_next_due():
    from app.schedule import next_due
    assert next_due(tpl("day", create_at="00:30"), ldn(2026, 12, 18, 9), tz=LONDON) == ldn(2026, 12, 19, 0, 30)
    assert next_due(tpl("day", create_at="10:00"), ldn(2026, 12, 18, 9), tz=LONDON) == ldn(2026, 12, 18, 10, 0)
    weekly = tpl("week", ["mon", "thu"], create_at="06:00")
    assert next_due(weekly, ldn(2026, 12, 15, 9), tz=LONDON) == ldn(2026, 12, 17, 6, 0)  # Tue → Thu
    assert next_due(weekly, ldn(2026, 12, 18, 9), tz=LONDON) == ldn(2026, 12, 21, 6, 0)  # Fri → next Mon
    assert next_due(tpl("year", ["03-21"]), ldn(2026, 12, 18), tz=LONDON) == ldn(2027, 3, 21, 0, 30)
