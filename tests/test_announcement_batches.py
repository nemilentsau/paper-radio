import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

import yaml

from paper_radio.discovery.announcement_batches import AnnouncementBatch, resolve_announcement_batch

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEDULE = REPO_ROOT / "config" / "arxiv_announcement_schedule.yaml"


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

    def test_fall_dst_transition_week_uses_each_cutoffs_actual_offset(self):
        batch = resolve_announcement_batch(DEFAULT_SCHEDULE, "2026-11-03")

        self.assertEqual(batch.submitted_at_start, "2026-10-30T18:00:00Z")
        self.assertEqual(batch.submitted_at_end, "2026-11-02T18:59:59Z")

    def test_weekend_listing_dates_are_rejected(self):
        for listing_date in ("2026-07-11", "2026-07-12"):
            with self.subTest(listing_date=listing_date):
                with self.assertRaisesRegex(ValueError, "listing date must be Monday through Friday"):
                    resolve_announcement_batch(DEFAULT_SCHEDULE, listing_date)

    def test_invalid_iso_listing_date_is_rejected(self):
        for listing_date in ("07/10/2026", "20260710", "2026-W28-5"):
            with self.subTest(listing_date=listing_date):
                with self.assertRaisesRegex(ValueError, "listing_date must use YYYY-MM-DD"):
                    resolve_announcement_batch(DEFAULT_SCHEDULE, listing_date)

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

    def test_override_reason_is_trimmed_and_must_not_be_whitespace(self):
        valid_override = """
  "2026-01-02":
    submitted_at_start: "2025-12-30T19:00:00Z"
    submitted_at_end: "2025-12-31T18:59:59Z"
    reason: "  New Year deferred announcement  "
"""
        whitespace_override = valid_override.replace(
            '"  New Year deferred announcement  "',
            '"   "',
        )
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(Path(tmp), schedule_yaml(overrides=valid_override))
            batch = resolve_announcement_batch(schedule, "2026-01-02")

            self.assertEqual(batch.deferred_reason, "New Year deferred announcement")

            schedule = write_schedule(Path(tmp), schedule_yaml(overrides=whitespace_override))
            with self.assertRaisesRegex(ValueError, "reason must be a non-empty string"):
                resolve_announcement_batch(schedule, "2026-01-02")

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

    def test_override_bounds_must_preserve_arxiv_minute_alignment(self):
        cases = {
            "start-second": (
                "2025-12-30T19:00:01Z",
                "2025-12-31T18:59:59Z",
                "submitted_at_start must align to minute start",
            ),
            "start-microsecond": (
                "2025-12-30T19:00:00.000001Z",
                "2025-12-31T18:59:59Z",
                "submitted_at_start must align to minute start",
            ),
            "end-second": (
                "2025-12-30T19:00:00Z",
                "2025-12-31T18:59:58Z",
                "submitted_at_end must align to minute end",
            ),
            "end-microsecond": (
                "2025-12-30T19:00:00Z",
                "2025-12-31T18:59:59.000001Z",
                "submitted_at_end must align to minute end",
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, (start, end, message) in cases.items():
                with self.subTest(name=name):
                    overrides = f"""
  "2026-01-02":
    submitted_at_start: "{start}"
    submitted_at_end: "{end}"
    reason: "New Year deferred announcement"
"""
                    schedule = write_schedule(Path(tmp), schedule_yaml(overrides=overrides))
                    with self.assertRaisesRegex(ValueError, message):
                        resolve_announcement_batch(schedule, "2026-01-02")

    def test_noncanonical_override_keys_cannot_alias_a_canonical_key(self):
        overrides = """
  "2026-01-02":
    submitted_at_start: "2025-12-30T19:00:00Z"
    submitted_at_end: "2025-12-31T18:59:59Z"
    reason: "Canonical override"
  "20260102":
    submitted_at_start: "2025-12-29T19:00:00Z"
    submitted_at_end: "2025-12-30T18:59:59Z"
    reason: "Aliasing override"
"""
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(Path(tmp), schedule_yaml(overrides=overrides))

            with self.assertRaisesRegex(ValueError, "listing override key must use YYYY-MM-DD"):
                resolve_announcement_batch(schedule, "2026-01-02")

    def test_noncanonical_override_listing_identity_is_rejected(self):
        for identity in ("20260102", "2026-W01-5"):
            with self.subTest(identity=identity), tempfile.TemporaryDirectory() as tmp:
                overrides = f"""
  "2026-01-02":
    listing_date: "{identity}"
    submitted_at_start: "2025-12-30T19:00:00Z"
    submitted_at_end: "2025-12-31T18:59:59Z"
    reason: "New Year deferred announcement"
"""
                schedule = write_schedule(Path(tmp), schedule_yaml(overrides=overrides))
                with self.assertRaisesRegex(ValueError, "listing_date must use YYYY-MM-DD"):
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
            'cutoff: "14:00"\n'
            'closed_announcement_dates: []\n'
            "listing_overrides:\n"
            '  "2026-01-02": {}\n'
            '  "2026-01-02": {}\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            schedule = write_schedule(Path(tmp), body)

            with self.assertRaisesRegex(yaml.YAMLError, "duplicate key"):
                resolve_announcement_batch(schedule, "2026-07-10")

    def test_direct_construction_preserves_valid_public_invariants(self):
        batch = AnnouncementBatch(
            listing_date="2026-07-10",
            submitted_at_start="2026-07-08T18:00:00Z",
            submitted_at_end="2026-07-09T17:59:59Z",
            timezone="America/New_York",
            schedule_kind="normal",
        )

        self.assertEqual(batch.arxiv_bounds(), ("202607081800", "202607091759"))

    def test_direct_deferred_construction_stores_trimmed_reason(self):
        batch = AnnouncementBatch(
            listing_date="2026-01-02",
            submitted_at_start="2025-12-30T19:00:00Z",
            submitted_at_end="2025-12-31T18:59:59Z",
            timezone="America/New_York",
            schedule_kind="deferred",
            deferred_reason="  New Year deferred announcement  ",
        )

        self.assertEqual(batch.deferred_reason, "New Year deferred announcement")

    def test_direct_construction_rejects_weekend_listing_dates(self):
        for listing_date in ("2026-07-11", "2026-07-12"):
            with self.subTest(listing_date=listing_date):
                with self.assertRaisesRegex(ValueError, "listing date must be Monday through Friday"):
                    AnnouncementBatch(
                        listing_date=listing_date,
                        submitted_at_start="2026-07-08T18:00:00Z",
                        submitted_at_end="2026-07-09T17:59:59Z",
                        timezone="America/New_York",
                        schedule_kind="normal",
                    )

    def test_direct_construction_rejects_non_string_schedule_kind(self):
        with self.assertRaisesRegex(ValueError, "schedule_kind must be normal or deferred"):
            AnnouncementBatch(
                listing_date="2026-07-10",
                submitted_at_start="2026-07-08T18:00:00Z",
                submitted_at_end="2026-07-09T17:59:59Z",
                timezone="America/New_York",
                schedule_kind=[],  # type: ignore[arg-type]
            )

    def test_direct_construction_rejects_invalid_public_invariants(self):
        valid = {
            "listing_date": "2026-07-10",
            "submitted_at_start": "2026-07-08T18:00:00Z",
            "submitted_at_end": "2026-07-09T17:59:59Z",
            "timezone": "America/New_York",
            "schedule_kind": "normal",
            "deferred_reason": "",
        }
        cases = {
            "listing-date": ({"listing_date": "20260710"}, "listing_date must use YYYY-MM-DD"),
            "start-not-utc-z": (
                {"submitted_at_start": "2026-07-08T18:00:00+00:00"},
                "submitted_at_start must be a canonical UTC timestamp ending in Z",
            ),
            "end-not-utc-z": (
                {"submitted_at_end": "2026-07-09T13:59:59-04:00"},
                "submitted_at_end must be a canonical UTC timestamp ending in Z",
            ),
            "start-alignment": (
                {"submitted_at_start": "2026-07-08T18:00:01Z"},
                "submitted_at_start must align to minute start",
            ),
            "end-alignment": (
                {"submitted_at_end": "2026-07-09T17:59:58Z"},
                "submitted_at_end must align to minute end",
            ),
            "inverted": (
                {
                    "submitted_at_start": "2026-07-10T18:00:00Z",
                    "submitted_at_end": "2026-07-09T17:59:59Z",
                },
                "submitted_at_start must not exceed submitted_at_end",
            ),
            "timezone": ({"timezone": "UTC"}, "timezone must be America/New_York"),
            "schedule-kind": ({"schedule_kind": "override"}, "schedule_kind must be normal or deferred"),
            "normal-reason": (
                {"deferred_reason": "not deferred"},
                "normal batch must not have a deferred_reason",
            ),
            "deferred-reason": (
                {"schedule_kind": "deferred", "deferred_reason": "   "},
                "deferred batch must have a non-empty deferred_reason",
            ),
        }
        for name, (changes, message) in cases.items():
            with self.subTest(name=name):
                values = {**valid, **changes}
                with self.assertRaisesRegex(ValueError, message):
                    AnnouncementBatch(**values)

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
