"""The schedule engine: which tasks should exist by now? Pure functions, no IO.

Rules (see the "Schedule engine" dev item):

- Each template has a period (`day | week | month | quarter | year`) and `on` dates
  in it. Each `on` entry is one **instance**, created on its date at `create_at`
  local time; `instance` is the entry's position in `on`. An empty `on` means one
  instance on the period's first day (every day, for `day`).
- Instances are independent: each appears on its own date whatever happened to
  the others.
- An instance **expires at the start of the next period, at `create_at`**, i.e.
  when the next period's tasks would be created. For a daily habit at 00:30 that
  is 00:30 the next day: `create_at` is the day boundary.
- A date that doesn't exist in a period falls on its last day: the 31st in a
  30-day month is the 30th, `02-29` outside a leap year is Feb 28. Two entries
  can therefore land on the same date; they stay separate instances.
- Times are wall-clock in the given zone. A `create_at` inside a DST gap (e.g.
  01:30 on the UK spring-forward night) happens an hour later on the clock (02:30);
  one inside the repeated hour happens the first time round.
- Weeks start on `week_starts_on`; a week's key is the ISO week of the Monday it
  contains, so `2026-W51` whether weeks start on Monday or Sunday.
"""

from __future__ import annotations

import calendar
import os
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.data_models.habit import WEEKDAYS, HabitTemplate, OnEntry, Period


@dataclass(frozen=True)
class PeriodSpan:
    key: str  # 2026-12-18 | 2026-W51 | 2026-12 | 2026-Q4 | 2026
    start: date  # first day, inclusive
    end: date  # first day of the next period (exclusive)


@dataclass(frozen=True)
class Due:
    """One instance that should exist: populate turns it into a task."""

    period_key: str
    instance: int
    created_for: date  # the date it's for (shown on the task / note)
    created_at: datetime  # when it's created (UTC)
    expires_at: datetime  # when it becomes missed if not done (UTC)


# --------------------------------------------------------------------------- #
# Periods
# --------------------------------------------------------------------------- #


def period_of(period: Period, day: date, week_starts_on: str = "mon") -> PeriodSpan:
    """The period of kind `period` that contains `day`."""
    if period is Period.DAY:
        return PeriodSpan(day.isoformat(), day, day + timedelta(days=1))
    if period is Period.WEEK:
        first = WEEKDAYS.index(week_starts_on)
        start = day - timedelta(days=(day.weekday() - first) % 7)
        monday = start + timedelta(days=(0 - first) % 7)
        iso = monday.isocalendar()
        return PeriodSpan(f"{iso.year}-W{iso.week:02d}", start, start + timedelta(days=7))
    if period is Period.MONTH:
        start = day.replace(day=1)
        return PeriodSpan(f"{day.year}-{day.month:02d}", start, _add_months(start, 1))
    if period is Period.QUARTER:
        q = (day.month - 1) // 3 + 1
        start = date(day.year, 3 * q - 2, 1)
        return PeriodSpan(f"{day.year}-Q{q}", start, _add_months(start, 3))
    start = date(day.year, 1, 1)
    return PeriodSpan(str(day.year), start, date(day.year + 1, 1, 1))


def _add_months(first_of_month: date, n: int) -> date:
    m = first_of_month.month - 1 + n
    return date(first_of_month.year + m // 12, m % 12 + 1, 1)


def _clamp(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def instance_dates(template: HabitTemplate, span: PeriodSpan, week_starts_on: str = "mon") -> list[tuple[int, date]]:
    """(instance, date) for each instance of `template` in `span`."""
    on = template.schedule.on
    if not on:
        return [(0, span.start)]
    return [(i, _on_date(template.schedule.period, entry, span, week_starts_on)) for i, entry in enumerate(on)]


def _on_date(period: Period, entry: OnEntry, span: PeriodSpan, week_starts_on: str) -> date:
    s = span.start
    if period is Period.WEEK:
        offset = (WEEKDAYS.index(entry) - WEEKDAYS.index(week_starts_on)) % 7
        return s + timedelta(days=offset)
    if period is Period.MONTH:
        last = calendar.monthrange(s.year, s.month)[1]
        return s.replace(day=last if entry == -1 else min(entry, last))
    if period is Period.QUARTER:
        month_of_q, dd = entry[1:].split("-")
        return _clamp(s.year, s.month + int(month_of_q) - 1, int(dd))
    if period is Period.YEAR:
        mm, dd = entry.split("-")
        return _clamp(s.year, int(mm), int(dd))
    raise ValueError(f"'on' entries aren't allowed for period {period.value!r}")


# --------------------------------------------------------------------------- #
# Due instances
# --------------------------------------------------------------------------- #


def at_local(day: date, t: time, tz: ZoneInfo) -> datetime:
    """The instant of wall-clock `day t` in `tz`, returned in UTC.

    UTC on purpose: Python compares and subtracts datetimes that share a tzinfo
    by wall clock, ignoring DST offsets, so mixing local times would be wrong
    across the clock changes. Convert with `.astimezone(tz)` only for display.
    """
    return datetime.combine(day, t, tzinfo=tz).astimezone(UTC)


def due_instances(
    template: HabitTemplate,
    now: datetime,
    *,
    since: datetime | None = None,
    week_starts_on: str = "mon",
    tz: ZoneInfo | None = None,
) -> list[Due]:
    """Instances of `template` that should exist at `now`, oldest first.

    Always the **live** ones (created by `now`, not yet expired). With `since`,
    also the expired ones created at or after `since`, so populate can catch up
    after missed runs (and mark them missed) without going back forever.
    `now` and `since` must be timezone-aware. Ignores `template.active`.
    """
    _require_aware(now, "now")
    if since is not None:
        _require_aware(since, "since")
        since = since.astimezone(UTC)
    now = now.astimezone(UTC)
    tz = tz or local_zone()
    period, create_at = template.schedule.period, template.schedule.create_at
    now_day = now.astimezone(tz).date()
    first_day = min(now_day, since.astimezone(tz).date()) if since else now_day

    # Start one period early: a live instance may belong to the previous period.
    span = period_of(period, period_of(period, first_day, week_starts_on).start - timedelta(days=1), week_starts_on)
    out: list[Due] = []
    while span.start <= now_day:
        expires = at_local(span.end, create_at, tz)
        for instance, day in instance_dates(template, span, week_starts_on):
            created = at_local(day, create_at, tz)
            if created > now:
                continue
            if expires > now or (since is not None and created >= since):
                out.append(Due(span.key, instance, day, created, expires))
        span = period_of(period, span.end, week_starts_on)
    out.sort(key=lambda d: (d.created_at, d.instance))
    return out


def is_expired(expires_at: datetime, now: datetime) -> bool:
    _require_aware(now, "now")
    return now.astimezone(UTC) >= expires_at.astimezone(UTC)


def _require_aware(dt: datetime, name: str) -> None:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware, got {dt!r}")


# --------------------------------------------------------------------------- #
# Local time zone
# --------------------------------------------------------------------------- #


def local_zone() -> ZoneInfo:
    """The machine's IANA zone: `$TZ`, else /etc/localtime's target, else UTC."""
    name = os.environ.get("TZ", "").lstrip(":")
    if not name:
        target = str(Path("/etc/localtime").resolve())
        if "zoneinfo/" in target:
            name = target.split("zoneinfo/", 1)[1]
    try:
        return ZoneInfo(name) if name else ZoneInfo("UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def next_due(
    template: HabitTemplate,
    now: datetime,
    *,
    week_starts_on: str = "mon",
    tz: ZoneInfo | None = None,
) -> datetime | None:
    """When the template's next task will be created (UTC), strictly after `now`."""
    _require_aware(now, "now")
    tz = tz or local_zone()
    now = now.astimezone(UTC)
    period, create_at = template.schedule.period, template.schedule.create_at
    span = period_of(period, now.astimezone(tz).date(), week_starts_on)
    for _ in range(3):  # this period, or the next; a third guards against an all-past period edge
        upcoming = [
            at_local(day, create_at, tz)
            for _, day in instance_dates(template, span, week_starts_on)
        ]
        later = sorted(t for t in upcoming if t > now)
        if later:
            return later[0]
        span = period_of(period, span.end, week_starts_on)
    return None


_KIND_PATTERNS = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), Period.DAY),
    (re.compile(r"^\d{4}-W\d{2}$"), Period.WEEK),
    (re.compile(r"^\d{4}-\d{2}$"), Period.MONTH),
    (re.compile(r"^\d{4}-Q\d$"), Period.QUARTER),
    (re.compile(r"^\d{4}$"), Period.YEAR),
]


def period_kind(period_key: str) -> Period | None:
    """Which kind of period a key names: `2026-W51` → week. None if unrecognised."""
    for pattern, kind in _KIND_PATTERNS:
        if pattern.match(period_key):
            return kind
    return None
