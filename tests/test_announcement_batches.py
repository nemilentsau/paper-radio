import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

import yaml

from paper_radio.discovery.announcement_batches import resolve_announcement_batch

DEFAULT_SCHEDULE = Path("config/arxiv_announcement_schedule.yaml")


def write_schedule(root: Path, body: str) -> Path:
    schedule = root / "schedule.yaml"
    schedule.write_text(body, encoding="utf-8")
    return schedule


def schedule_yaml(*, overrides: str = "{}", closed_dates: str = "[]") -> str:
    return (
        'timezone: "America/New_York"\n'
        'cutoff: "14:00"\n'
        f"closed_announcement_dates: {closed_dates}\n"
        f"listing_overrides: {overrides}\n"
    )


class AnnouncementBatchTest(unittest.TestCase):
    def test_all_weekday_listings_use_their_eastern_cutoff_intervals(self):
        expected = {
            "2026-07-13": ("2026-07-09T18:00:00Z", "2026-07-10T17:59:59Z"),
            "2026-07-14": ("2026-07-10T18:00:00Z", "2026-07-13T17:59:59Z"),
            "2026-07-15": ("2026-07-13T18:00:00Z", "2026-07-14T17:59:59Z"),
            "2026-07-16": ("2026-07-14T18:00:00Z", "2026-07-15T17:59:59Z"),
            "2026-07-10": ("2026-07-08T18:00:00Z", "2026-07-09T17:59:59Z"),
        }

        for listing_date, bounds in expected.items():
            with self.subTest(listing_date=listing_date):
                batch = resolve_announcement_batch(DEFAULT_SCHEDULE, listing_date)
                self.assertEqual((batch.submitted_at_start, batch.submitted_at_end), bounds)
                self.assertEqual(batch.listing_date, listing_date)
                self.assertEqual(batch.timezone, "America/New_York")
                self.assertEqual(batch.schedule_kind, "normal")
                self.assertEqual(batch.deferred_reason, "")

    def test_friday_listing_has_exact_arxiv_minute_bounds(self):
        batch = resolve_announcement_batch(DEFAULT_SCHEDULE, "2026-07-10")

        self.assertEqual(batch.arxiv_bounds(), ("202607081800", "202607091759"))

    def test_january_listing_uses_standard_time(self):
        batch = resolve_announcement_batch(DEFAULT_SCHEDULE, "2026-01-09")

        self.assertEqual(batch.submitted_at_start, "2026-01-07T19:00:00Z")
        self.assertEqual(batch.submitted_at_end, "2026-01-08T18:59:59Z")

    def test_dst_transition_week_uses_each_cutoffs_actual_offset(self):
        batch = resolve_announcement_batch(DEFAULT_SCHEDULE, "2026-03-10")

        self.assertEqual(batch.submitted_at_start, "2026-03-06T19:00:00Z")
        self.assertEqual(batch.submitted_at_end, "2026-03-09T17:59:59Z")

    def test_weekend_listing_dates_are_rejected(self):
        for listing_date in ("2026-07-11", "2026-07-12"):
            with self.subTest(listing_date=listing_date):
                with self.assertRaisesRegex(ValueError, "listing date must be Monday through Friday"):
                    resolve_announcement_batch(DEFAULT_SCHEDULE, listing_date)

    def test_invalid_iso_listing_date_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Invalid isoformat string"):
            resolve_announcement_batch(DEFAULT_SCHEDULE, "07/10/2026")

    def test_official_closed_announcement_requires_explicit_override(self):
        with self.assertRaisesRegex(ValueError, "closed announcement requires explicit listing override"):
            resolve_announcement_batch(DEFAULT_SCHEDULE, "2026-01-02")

    def test_matching_override_resolves_deferred_batch_and_normalizes_to_utc(self):
        overrides = """
  "2026-01-02":
    listing_date: "2026-01-02"
    submitted_at_start: "2025-12-30T14:00:00-05:00"
    submitted_at_end: "2025-12-31T13:59:59-05:00"
    reason: "New Year deferred announcement"
"""
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(
                Path(tmp),
                schedule_yaml(overrides=overrides, closed_dates='["2026-01-01"]'),
            )

            batch = resolve_announcement_batch(schedule, "2026-01-02")

        self.assertEqual(batch.listing_date, "2026-01-02")
        self.assertEqual(batch.submitted_at_start, "2025-12-30T19:00:00Z")
        self.assertEqual(batch.submitted_at_end, "2025-12-31T18:59:59Z")
        self.assertEqual(batch.timezone, "America/New_York")
        self.assertEqual(batch.schedule_kind, "deferred")
        self.assertEqual(batch.deferred_reason, "New Year deferred announcement")
        with self.assertRaises(FrozenInstanceError):
            batch.schedule_kind = "normal"  # type: ignore[misc]

    def test_override_listing_identity_must_match_map_key(self):
        overrides = """
  "2026-01-02":
    listing_date: "2026-01-05"
    submitted_at_start: "2025-12-30T19:00:00Z"
    submitted_at_end: "2025-12-31T18:59:59Z"
    reason: "New Year deferred announcement"
"""
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(Path(tmp), schedule_yaml(overrides=overrides))

            with self.assertRaisesRegex(ValueError, "override listing_date must match key"):
                resolve_announcement_batch(schedule, "2026-01-02")

    def test_override_start_must_not_exceed_end(self):
        overrides = """
  "2026-01-02":
    submitted_at_start: "2025-12-31T19:00:00Z"
    submitted_at_end: "2025-12-31T18:59:59Z"
    reason: "New Year deferred announcement"
"""
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(Path(tmp), schedule_yaml(overrides=overrides))

            with self.assertRaisesRegex(ValueError, "listing override start must not exceed end"):
                resolve_announcement_batch(schedule, "2026-01-02")

    def test_malformed_override_fields_are_rejected(self):
        cases = {
            "non-mapping": ('{"2026-01-02": []}', "must be an object"),
            "missing-start": (
                '{"2026-01-02": {submitted_at_end: "2025-12-31T18:59:59Z", reason: deferred}}',
                "submitted_at_start must be a non-empty string",
            ),
            "malformed-start": (
                '{"2026-01-02": {submitted_at_start: yesterday, '
                'submitted_at_end: "2025-12-31T18:59:59Z", reason: deferred}}',
                "submitted_at_start must be an ISO timestamp",
            ),
            "naive-end": (
                '{"2026-01-02": {submitted_at_start: "2025-12-30T19:00:00Z", '
                'submitted_at_end: "2025-12-31T18:59:59", reason: deferred}}',
                "submitted_at_end must include a UTC offset",
            ),
            "empty-reason": (
                '{"2026-01-02": {submitted_at_start: "2025-12-30T19:00:00Z", '
                'submitted_at_end: "2025-12-31T18:59:59Z", reason: ""}}',
                "reason must be a non-empty string",
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, (overrides, message) in cases.items():
                with self.subTest(name=name):
                    schedule = write_schedule(Path(tmp), schedule_yaml(overrides=overrides))
                    with self.assertRaisesRegex(ValueError, message):
                        resolve_announcement_batch(schedule, "2026-01-02")

    def test_invalid_schedule_root_and_field_types_are_rejected(self):
        cases = {
            "root": ("[]\n", "schedule must be an object"),
            "timezone": (
                'timezone: 5\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: {}\n',
                "timezone must be a non-empty string",
            ),
            "wrong-zone": (
                'timezone: "UTC"\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: {}\n',
                "timezone must be America/New_York",
            ),
            "closed-dates": (
                'timezone: "America/New_York"\n'
                'cutoff: "14:00"\n'
                "closed_announcement_dates: nope\n"
                "listing_overrides: {}\n",
                "closed_announcement_dates must be a list",
            ),
            "closed-date-item": (
                'timezone: "America/New_York"\n'
                'cutoff: "14:00"\n'
                "closed_announcement_dates: [5]\n"
                "listing_overrides: {}\n",
                r"closed_announcement_dates\[0\] must be an ISO date string",
            ),
            "overrides": (
                'timezone: "America/New_York"\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: []\n',
                "listing_overrides must be an object",
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, (body, message) in cases.items():
                with self.subTest(name=name):
                    schedule = write_schedule(Path(tmp), body)
                    with self.assertRaisesRegex(ValueError, message):
                        resolve_announcement_batch(schedule, "2026-07-10")

    def test_malformed_cutoff_times_are_rejected(self):
        for cutoff in ("2pm", "14:00:00", "24:00"):
            with self.subTest(cutoff=cutoff), tempfile.TemporaryDirectory() as tmp:
                schedule = write_schedule(
                    Path(tmp),
                    schedule_yaml().replace('cutoff: "14:00"', f'cutoff: "{cutoff}"'),
                )
                with self.assertRaisesRegex(ValueError, "cutoff must use HH:MM 24-hour time"):
                    resolve_announcement_batch(schedule, "2026-07-10")

    def test_malformed_yaml_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(Path(tmp), "timezone: [\n")

            with self.assertRaises(yaml.YAMLError):
                resolve_announcement_batch(schedule, "2026-07-10")

    def test_duplicate_yaml_keys_are_rejected(self):
        body = (
            'timezone: "America/New_York"\n'
            'timezone: "UTC"\n'
            'cutoff: "14:00"\n'
            'closed_announcement_dates: []\n'
            'listing_overrides: {}\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(Path(tmp), body)

            with self.assertRaisesRegex(yaml.YAMLError, "duplicate key"):
                resolve_announcement_batch(schedule, "2026-07-10")

    def test_checked_in_schedule_contains_official_2026_closed_dates(self):
        config = yaml.safe_load(DEFAULT_SCHEDULE.read_text(encoding="utf-8"))

        self.assertEqual(config["timezone"], "America/New_York")
        self.assertEqual(config["cutoff"], "14:00")
        self.assertEqual(
            config["closed_announcement_dates"],
            [
                "2026-01-01",
                "2026-01-19",
                "2026-06-19",
                "2026-07-03",
                "2026-09-07",
                "2026-11-26",
                "2026-12-25",
                "2026-12-29",
                "2026-12-31",
            ],
        )
        self.assertEqual(config["listing_overrides"], {})


if __name__ == "__main__":
    unittest.main()
