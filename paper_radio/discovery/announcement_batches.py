import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml
from yaml.constructor import ConstructorError

ARXIV_TIMEZONE = "America/New_York"
_CUTOFF_PATTERN = re.compile(r"\d{2}:\d{2}")
_LISTING_DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}")
_UTC_TIMESTAMP_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
_WEEKDAY_OFFSETS = {
    0: (-4, -3, -1),
    1: (-4, -1, -1),
    2: (-2, -1, -1),
    3: (-2, -1, -1),
    4: (-2, -1, -1),
}


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        mapping: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                duplicate = key in mapping
            except TypeError as error:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    "found unhashable key",
                    key_node.start_mark,
                ) from error
            if duplicate:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


@dataclass(frozen=True)
class AnnouncementBatch:
    listing_date: str
    submitted_at_start: str
    submitted_at_end: str
    timezone: str
    schedule_kind: str
    deferred_reason: str = ""

    def __post_init__(self) -> None:
        listing = _parse_listing_date(self.listing_date, "listing_date")
        if listing.weekday() > 4:
            raise ValueError("listing date must be Monday through Friday")
        start = _parse_canonical_utc_timestamp(self.submitted_at_start, "submitted_at_start")
        end = _parse_canonical_utc_timestamp(self.submitted_at_end, "submitted_at_end")
        _validate_minute_alignment(start, "submitted_at_start", second=0)
        _validate_minute_alignment(end, "submitted_at_end", second=59)
        if start > end:
            raise ValueError("submitted_at_start must not exceed submitted_at_end")
        if self.timezone != ARXIV_TIMEZONE:
            raise ValueError(f"timezone must be {ARXIV_TIMEZONE}")
        if not isinstance(self.schedule_kind, str) or self.schedule_kind not in {"normal", "deferred"}:
            raise ValueError("schedule_kind must be normal or deferred")
        if self.schedule_kind == "normal" and self.deferred_reason != "":
            raise ValueError("normal batch must not have a deferred_reason")
        if self.schedule_kind == "deferred":
            if not isinstance(self.deferred_reason, str) or not self.deferred_reason.strip():
                raise ValueError("deferred batch must have a non-empty deferred_reason")
            object.__setattr__(self, "deferred_reason", self.deferred_reason.strip())

    def arxiv_bounds(self) -> tuple[str, str]:
        return (
            datetime.fromisoformat(self.submitted_at_start.replace("Z", "+00:00")).strftime("%Y%m%d%H%M"),
            datetime.fromisoformat(self.submitted_at_end.replace("Z", "+00:00")).strftime("%Y%m%d%H%M"),
        )


@dataclass(frozen=True)
class _ListingOverride:
    submitted_at_start: datetime
    submitted_at_end: datetime
    reason: str


@dataclass(frozen=True)
class _Schedule:
    cutoff: time
    closed_announcement_dates: frozenset[str]
    listing_overrides: Mapping[str, _ListingOverride]


def _required_mapping(value: object, label: str) -> Mapping[object, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be an object")
    return value


def _required_string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must be a non-empty string")
    return value


def _required_trimmed_string(value: object, label: str) -> str:
    raw = _required_string(value, label)
    trimmed = raw.strip()
    if not trimmed:
        raise ValueError(f"{label} must be a non-empty string")
    return trimmed


def _parse_cutoff(value: object) -> time:
    if not isinstance(value, str) or _CUTOFF_PATTERN.fullmatch(value) is None:
        raise ValueError("cutoff must use HH:MM 24-hour time")
    try:
        return time.fromisoformat(value)
    except ValueError as error:
        raise ValueError("cutoff must use HH:MM 24-hour time") from error


def _parse_iso_date(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be an ISO date string")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as error:
        raise ValueError(f"{label} must be an ISO date string") from error


def _parse_listing_date(value: object, label: str) -> date:
    if not isinstance(value, str) or _LISTING_DATE_PATTERN.fullmatch(value) is None:
        raise ValueError(f"{label} must use YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{label} must use YYYY-MM-DD") from error


def _parse_timestamp(value: object, label: str) -> datetime:
    raw = _required_string(value, label)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{label} must be an ISO timestamp") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{label} must include a UTC offset")
    return parsed


def _parse_canonical_utc_timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str) or _UTC_TIMESTAMP_PATTERN.fullmatch(value) is None:
        raise ValueError(f"{label} must be a canonical UTC timestamp ending in Z")
    try:
        return datetime.fromisoformat(value.removesuffix("Z") + "+00:00")
    except ValueError as error:
        raise ValueError(f"{label} must be a canonical UTC timestamp ending in Z") from error


def _validate_minute_alignment(value: datetime, label: str, *, second: int) -> None:
    normalized = value.astimezone(UTC)
    if normalized.second != second or normalized.microsecond != 0:
        boundary = "start" if second == 0 else "end"
        raise ValueError(f"{label} must align to minute {boundary}")


def _parse_override(key: str, value: object) -> _ListingOverride:
    label = f"listing_overrides.{key}"
    override = _required_mapping(value, label)
    if "listing_date" in override:
        identity = _parse_listing_date(override.get("listing_date"), f"{label}.listing_date").isoformat()
        if identity != key:
            raise ValueError("override listing_date must match key")
    start = _parse_timestamp(override.get("submitted_at_start"), f"{label}.submitted_at_start")
    end = _parse_timestamp(override.get("submitted_at_end"), f"{label}.submitted_at_end")
    _validate_minute_alignment(start, "override submitted_at_start", second=0)
    _validate_minute_alignment(end, "override submitted_at_end", second=59)
    if start > end:
        raise ValueError("listing override start must not exceed end")
    return _ListingOverride(
        submitted_at_start=start,
        submitted_at_end=end,
        reason=_required_trimmed_string(override.get("reason"), f"{label}.reason"),
    )


def _load_schedule(schedule_path: Path) -> _Schedule:
    raw = yaml.load(schedule_path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    config = _required_mapping(raw, "schedule")
    timezone = _required_string(config.get("timezone"), "timezone")
    if timezone != ARXIV_TIMEZONE:
        raise ValueError(f"timezone must be {ARXIV_TIMEZONE}")

    closed_raw = config.get("closed_announcement_dates")
    if not isinstance(closed_raw, list):
        raise ValueError("closed_announcement_dates must be a list")
    closed_dates = frozenset(
        _parse_iso_date(value, f"closed_announcement_dates[{index}]")
        for index, value in enumerate(closed_raw)
    )

    overrides_raw = _required_mapping(config.get("listing_overrides"), "listing_overrides")
    overrides: dict[str, _ListingOverride] = {}
    for key, value in overrides_raw.items():
        listing_key = _parse_listing_date(key, "listing override key").isoformat()
        if listing_key in overrides:
            raise ValueError(f"duplicate listing override for {listing_key}")
        overrides[listing_key] = _parse_override(listing_key, value)

    return _Schedule(
        cutoff=_parse_cutoff(config.get("cutoff")),
        closed_announcement_dates=closed_dates,
        listing_overrides=overrides,
    )


def _utc_iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def resolve_announcement_batch(schedule_path: Path, listing_date: str) -> AnnouncementBatch:
    schedule = _load_schedule(schedule_path)
    listing = _parse_listing_date(listing_date, "listing_date")
    if listing.weekday() > 4:
        raise ValueError("listing date must be Monday through Friday")

    override = schedule.listing_overrides.get(listing_date)
    if override is not None:
        return AnnouncementBatch(
            listing_date=listing_date,
            submitted_at_start=_utc_iso(override.submitted_at_start),
            submitted_at_end=_utc_iso(override.submitted_at_end),
            timezone=ARXIV_TIMEZONE,
            schedule_kind="deferred",
            deferred_reason=override.reason,
        )

    start_offset, end_offset, announcement_offset = _WEEKDAY_OFFSETS[listing.weekday()]
    announcement_date = listing + timedelta(days=announcement_offset)
    if announcement_date.isoformat() in schedule.closed_announcement_dates:
        raise ValueError("closed announcement requires explicit listing override")

    zone = ZoneInfo(ARXIV_TIMEZONE)
    start_local = datetime.combine(listing + timedelta(days=start_offset), schedule.cutoff, zone)
    end_local = datetime.combine(listing + timedelta(days=end_offset), schedule.cutoff, zone) - timedelta(seconds=1)
    return AnnouncementBatch(
        listing_date=listing_date,
        submitted_at_start=_utc_iso(start_local),
        submitted_at_end=_utc_iso(end_local),
        timezone=zone.key,
        schedule_kind="normal",
    )
