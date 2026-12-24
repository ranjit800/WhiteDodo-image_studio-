from datetime import UTC, datetime


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def utcnow() -> datetime:
    return datetime.now(UTC)


def elapsed_seconds_since(value: datetime | None) -> int:
    if not value:
        return 0
    return max(0, int((utcnow() - as_utc(value)).total_seconds()))


def elapsed_milliseconds_between(start: datetime, end: datetime) -> int:
    return round(max(0, (as_utc(end) - as_utc(start)).total_seconds()) * 1000)


def elapsed_milliseconds_since(value: datetime | None) -> int:
    if not value:
        return 0
    return elapsed_milliseconds_between(as_utc(value), utcnow())
