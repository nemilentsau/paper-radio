import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from paper_radio.discovery.announcement_batches import AnnouncementBatch
from paper_radio.discovery.arxiv import ArxivPaginationError
from paper_radio.discovery.presets import (
    DiscoveryPreset,
    DiscoveryQuery,
    candidate_path_for_preset,
    default_candidate_dates_for_run,
    fetch_candidates_for_preset,
    load_discovery_presets,
)
from paper_radio.records.candidates import CandidatePaths

EMPTY_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
</feed>
"""


def atom_with_categories(source_id: str, updated: str, categories: list[str]) -> str:
    category_tags = "\n".join(f'    <category term="{category}" />' for category in categories)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/{source_id}v1</id>
    <updated>{updated}</updated>
    <published>{updated}</published>
    <title>Preset Candidate {source_id}</title>
    <summary>Representative category candidate for a preset-driven candidate shortlist.</summary>
    <author><name>Example Author</name></author>
{category_tags}
  </entry>
</feed>
"""


def atom_with_entries(entries: list[tuple[str, list[str]]]) -> str:
    rendered_entries = []
    for source_id, categories in entries:
        category_tags = "\n".join(f'    <category term="{category}" />' for category in categories)
        rendered_entries.append(
            f"""  <entry>
    <id>http://arxiv.org/abs/{source_id}v1</id>
    <updated>2026-07-09T12:00:00Z</updated>
    <published>2026-07-09T12:00:00Z</published>
    <title>Preset Candidate {source_id}</title>
    <summary>Representative category candidate for a preset-driven candidate shortlist.</summary>
    <author><name>Example Author</name></author>
{category_tags}
  </entry>"""
        )
    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<feed xmlns="http://www.w3.org/2005/Atom">',
            *rendered_entries,
            "</feed>",
            "",
        ]
    )


def announcement_batch() -> AnnouncementBatch:
    return AnnouncementBatch(
        listing_date="2026-07-10",
        submitted_at_start="2026-07-08T18:00:00Z",
        submitted_at_end="2026-07-09T17:59:59Z",
        timezone="America/New_York",
        schedule_kind="normal",
    )


def small_preset(*, min_candidates: int = 1) -> DiscoveryPreset:
    return DiscoveryPreset(
        name="applied",
        output_name="arxiv_applied_domain",
        default_episode_slug="02_applied_domain_ml_roundup",
        default_episode_type="applied_domain_ml_roundup",
        default_title_template="Applied-domain ML roundup for {run_date}",
        min_candidates=min_candidates,
        queries=(
            DiscoveryQuery(
                name="bio_medicine",
                label="Bio, medicine, and clinical workflows",
                category_groups=(("q-bio.QM",), ("cs.CL",)),
            ),
        ),
    )


def overlapping_preset() -> DiscoveryPreset:
    return DiscoveryPreset(
        name="applied",
        output_name="arxiv_applied_domain",
        default_episode_slug="02_applied_domain_ml_roundup",
        default_episode_type="applied_domain_ml_roundup",
        default_title_template="Applied-domain ML roundup for {run_date}",
        min_candidates=1,
        queries=(
            DiscoveryQuery(
                name="bio_medicine",
                label="Bio, medicine, and clinical workflows",
                category_groups=(("q-bio.QM",), ("cs.CL",)),
            ),
            DiscoveryQuery(
                name="scientific_discovery",
                label="Scientific literature and discovery workflows",
                category_groups=(("q-bio.QM",), ("cs.CL",)),
            ),
        ),
    )


def overlapping_batch_preset() -> DiscoveryPreset:
    preset = overlapping_preset()
    return DiscoveryPreset(
        name=preset.name,
        output_name=preset.output_name,
        default_episode_slug=preset.default_episode_slug,
        default_episode_type=preset.default_episode_type,
        default_title_template=preset.default_title_template,
        min_candidates=preset.min_candidates,
        queries=(
            DiscoveryQuery(
                name="bio_medicine",
                label="Bio, medicine, and clinical workflows",
                category_groups=(("q-bio.QM",),),
            ),
            DiscoveryQuery(
                name="scientific_discovery",
                label="Scientific literature and discovery workflows",
                category_groups=(("cs.CL",),),
            ),
        ),
    )


class DiscoveryPresetsTest(unittest.TestCase):
    def test_candidate_paths_retains_backwards_compatible_universe_default(self):
        paths = CandidatePaths(Path("candidates.json"), Path("candidates.md"))

        self.assertIsNone(paths.universe_path)

    def test_config_exposes_two_top_level_discovery_presets(self):
        presets = load_discovery_presets(Path.cwd())

        self.assertEqual(set(presets), {"frontier", "applied"})
        self.assertEqual(presets["frontier"].output_name, "arxiv")
        self.assertEqual(presets["applied"].output_name, "arxiv_applied_domain")
        self.assertEqual(len(presets["applied"].queries), 10)

    def test_applied_queries_use_one_non_ai_domain_group_each(self):
        applied = load_discovery_presets(Path.cwd())["applied"]

        self.assertEqual(
            [(query.name, query.category_groups) for query in applied.queries],
            [
                ("bio_medicine", (("q-bio.QM", "q-bio.GN", "q-bio.NC"),)),
                (
                    "clinical_translational",
                    (("q-bio.TO", "q-bio.CB", "q-bio.MN", "physics.med-ph"),),
                ),
                ("chemistry_materials", (("physics.chem-ph", "cond-mat.mtrl-sci"),)),
                (
                    "earth_climate_weather",
                    (("physics.ao-ph", "physics.geo-ph", "astro-ph.EP"),),
                ),
                (
                    "finance_modeling",
                    (("q-fin.CP", "q-fin.EC", "q-fin.GN", "q-fin.PM", "q-fin.RM", "econ.EM"),),
                ),
                (
                    "remote_sensing_geospatial",
                    (("eess.IV", "eess.SP", "physics.geo-ph"),),
                ),
                ("robotics_autonomy", (("cs.RO", "eess.SY"),)),
                (
                    "scientific_discovery",
                    (
                        (
                            "q-bio.QM",
                            "physics.chem-ph",
                            "cond-mat.mtrl-sci",
                            "astro-ph.CO",
                            "physics.comp-ph",
                        ),
                    ),
                ),
                ("security_software_operations", (("cs.CR", "cs.SE", "cs.DC"),)),
                (
                    "social_policy_human_systems",
                    (("cs.CY", "cs.HC", "econ.GN", "stat.AP", "physics.soc-ph"),),
                ),
            ],
        )

    def test_candidate_path_comes_from_preset_output_name(self):
        preset = small_preset()

        self.assertEqual(
            candidate_path_for_preset(Path("/tmp/paper-radio"), preset, "2026-05-25"),
            Path("/tmp/paper-radio/data/candidates/2026-05-25/arxiv_applied_domain.json"),
        )

    def test_default_candidate_dates_are_d_minus_one_through_d_minus_three(self):
        self.assertEqual(
            default_candidate_dates_for_run("2026-05-25"),
            ["2026-05-24", "2026-05-23", "2026-05-22"],
        )

    def test_preset_fetch_defaults_to_unbounded_submitted_date_pull_with_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []
            responses = [
                atom_with_categories("2605.11111", "2026-05-24T00:00:00Z", ["q-bio.QM", "cs.CL"]),
                atom_with_categories("2605.22222", "2026-05-24T01:00:00Z", ["q-bio.QM", "cs.CL"]),
                EMPTY_ATOM,
            ]

            def fake_fetch_text(url: str, **_kwargs) -> str:
                fetched_urls.append(url)
                return responses.pop(0)

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_candidates_for_preset(
                    root,
                    small_preset(),
                    run_date="2026-05-25",
                    candidate_date=None,
                    page_size=1,
                    processed_paper_ids=set(),
                )

            queries = [parse_qs(urlparse(url).query)["search_query"][0] for url in fetched_urls]
            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")

        self.assertEqual(len(queries), 3)
        self.assertIn("submittedDate:[202605240000 TO 202605242359]", queries[0])
        self.assertEqual(paths.json_path.name, "arxiv_applied_domain.json")
        self.assertEqual(len(candidates), 2)
        self.assertEqual(candidates[0]["candidate_preset"], "applied")
        self.assertEqual(candidates[0]["candidate_queries"], ["bio_medicine"])
        self.assertEqual(candidates[0]["candidate_query_labels"], ["Bio, medicine, and clinical workflows"])
        self.assertEqual(candidates[0]["candidate_submitted_date"], "2026-05-24")
        self.assertIn("arXiv query mode: submitted-date preset windows", markdown)
        self.assertIn("Max candidates per query: unbounded", markdown)
        self.assertIn("arXiv request timeout seconds:", markdown)

    def test_preset_fetch_passes_request_timeout_to_arxiv_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            calls: list[float] = []

            def fake_fetch_records(*_args, request_timeout_seconds: float, **_kwargs):
                calls.append(request_timeout_seconds)
                return []

            with patch(
                "paper_radio.discovery.presets.fetch_arxiv_records_until_exhausted",
                side_effect=fake_fetch_records,
            ):
                fetch_candidates_for_preset(
                    root,
                    small_preset(),
                    run_date="2026-05-25",
                    candidate_date="2026-05-24",
                    request_timeout_seconds=90.0,
                    processed_paper_ids=set(),
                )

        self.assertEqual(calls, [90.0])

    def test_preset_fetch_merges_overlapping_yaml_queries_without_stale_scalar_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            responses = [
                atom_with_categories("2605.11111", "2026-05-24T00:00:00Z", ["q-bio.QM", "cs.CL"]),
                EMPTY_ATOM,
                atom_with_categories("2605.11111", "2026-05-24T00:00:00Z", ["q-bio.QM", "cs.CL"]),
                EMPTY_ATOM,
            ]

            def fake_fetch_text(url: str, **_kwargs) -> str:
                return responses.pop(0)

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_candidates_for_preset(
                    root,
                    overlapping_preset(),
                    run_date="2026-05-25",
                    candidate_date="2026-05-24",
                    page_size=100,
                    max_candidates_per_query=100,
                    processed_paper_ids=set(),
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertNotIn("candidate_query", candidates[0])
        self.assertEqual(candidates[0]["candidate_queries"], ["bio_medicine", "scientific_discovery"])
        self.assertEqual(
            candidates[0]["candidate_query_labels"],
            ["Bio, medicine, and clinical workflows", "Scientific literature and discovery workflows"],
        )
        self.assertEqual(candidates[0]["source_query_category_groups"], [["q-bio.QM"], ["cs.CL"]])

    def test_domain_only_paper_is_deduplicated_across_overlapping_applied_queries(self):
        applied = load_discovery_presets(Path.cwd())["applied"]
        fetched_urls: list[str] = []
        q_bio_response_counts = {"bio_medicine": 0, "scientific_discovery": 0}

        def fake_fetch_text(url: str, **_kwargs) -> str:
            fetched_urls.append(url)
            search_query = parse_qs(urlparse(url).query)["search_query"][0]
            for lane_name in q_bio_response_counts:
                lane = next(query for query in applied.queries if query.name == lane_name)
                lane_search = " AND ".join(
                    "(" + " OR ".join(f"cat:{category}" for category in group) + ")"
                    for group in lane.category_groups
                )
                if search_query == (
                    f"({lane_search}) AND submittedDate:[202607090000 TO 202607092359]"
                ):
                    q_bio_response_counts[lane_name] += 1
                    if q_bio_response_counts[lane_name] == 1:
                        return atom_with_categories(
                            "2607.09001",
                            "2026-07-09T12:00:00Z",
                            ["q-bio.QM"],
                        )
            return EMPTY_ATOM

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_candidates_for_preset(
                    root,
                    applied,
                    run_date="2026-07-10",
                    candidate_date="2026-07-09",
                    page_size=1,
                    processed_paper_ids=set(),
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual(q_bio_response_counts, {"bio_medicine": 2, "scientific_discovery": 2})
        self.assertEqual(len(fetched_urls), 12)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["candidate_queries"], ["bio_medicine", "scientific_discovery"])

    def test_preset_fetch_falls_back_to_d_minus_two_and_d_minus_three_until_minimum_met(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []
            responses = [
                EMPTY_ATOM,
                atom_with_categories("2605.22222", "2026-05-23T00:00:00Z", ["q-bio.QM", "cs.CL"]),
                EMPTY_ATOM,
                atom_with_categories("2605.33333", "2026-05-22T00:00:00Z", ["q-bio.QM", "cs.CL"]),
                EMPTY_ATOM,
            ]

            def fake_fetch_text(url: str, **_kwargs) -> str:
                fetched_urls.append(url)
                return responses.pop(0)

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_candidates_for_preset(
                    root,
                    small_preset(min_candidates=2),
                    run_date="2026-05-25",
                    candidate_date=None,
                    page_size=100,
                    max_candidates_per_query=100,
                    processed_paper_ids=set(),
                )

            queries = [parse_qs(urlparse(url).query)["search_query"][0] for url in fetched_urls]
            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertTrue(any("submittedDate:[202605240000 TO 202605242359]" in query for query in queries))
        self.assertTrue(any("submittedDate:[202605230000 TO 202605232359]" in query for query in queries))
        self.assertTrue(any("submittedDate:[202605220000 TO 202605222359]" in query for query in queries))
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.22222", "arxiv-2605.33333"])

    def test_explicit_candidate_date_uses_only_that_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []
            responses = [
                atom_with_categories("2605.44444", "2026-05-21T00:00:00Z", ["q-bio.QM", "cs.CL"]),
                EMPTY_ATOM,
            ]

            def fake_fetch_text(url: str, **_kwargs) -> str:
                fetched_urls.append(url)
                return responses.pop(0)

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                fetch_candidates_for_preset(
                    root,
                    small_preset(),
                    run_date="2026-05-25",
                    candidate_date="2026-05-21",
                    page_size=100,
                    max_candidates_per_query=100,
                    processed_paper_ids=set(),
                )

            queries = [parse_qs(urlparse(url).query)["search_query"][0] for url in fetched_urls]

        self.assertEqual(len(queries), 2)
        self.assertTrue(all("submittedDate:[202605210000 TO 202605212359]" in query for query in queries))

    def test_candidate_date_and_announcement_batch_are_mutually_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "candidate_date and announcement_batch"):
                fetch_candidates_for_preset(
                    Path(tmp),
                    small_preset(),
                    run_date="2026-07-12",
                    candidate_date="2026-07-09",
                    announcement_batch=announcement_batch(),
                    processed_paper_ids=set(),
                )

    def test_announcement_batch_captures_complete_stable_universe_before_prior_use_exclusion(self):
        preset = overlapping_batch_preset()
        query_entries = {
            "bio_medicine": [
                ("2607.00002", ["q-bio.QM", "cs.CL"]),
                ("2607.00001", ["q-bio.QM", "cs.CL"]),
            ],
            "scientific_discovery": [
                ("2607.00003", ["q-bio.QM", "cs.CL"]),
                ("2607.00001", ["q-bio.QM", "cs.CL"]),
            ],
        }
        query_searches = {
            query.name: " AND ".join(
                "(" + " OR ".join(f"cat:{category}" for category in group) + ")"
                for group in query.category_groups
            )
            for query in preset.queries
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_pages: list[tuple[str, int, int, str]] = []

            def fake_fetch_text(url: str, **_kwargs) -> str:
                parameters = parse_qs(urlparse(url).query)
                search_query = parameters["search_query"][0]
                start = int(parameters["start"][0])
                max_results = int(parameters["max_results"][0])
                query_name = next(name for name, text in query_searches.items() if f"({text}) AND" in search_query)
                fetched_pages.append((query_name, start, max_results, search_query))
                page = query_entries[query_name][start : start + max_results]
                return atom_with_entries(page)

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                first_paths = fetch_candidates_for_preset(
                    root,
                    preset,
                    run_date="2026-07-12",
                    candidate_date=None,
                    announcement_batch=announcement_batch(),
                    page_size=1,
                    max_candidates_per_query=1,
                    processed_paper_ids={"arxiv-2607.00002"},
                )
                first_universe_path = first_paths.universe_path
                self.assertIsNotNone(first_universe_path)
                assert first_universe_path is not None
                first_receipt_bytes = first_universe_path.read_bytes()
                first_receipt = json.loads(first_receipt_bytes)
                first_candidates = json.loads(first_paths.json_path.read_text(encoding="utf-8"))
                first_pages = list(fetched_pages)
                fetched_pages.clear()

                second_paths = fetch_candidates_for_preset(
                    root,
                    preset,
                    run_date="2026-07-12",
                    candidate_date=None,
                    announcement_batch=announcement_batch(),
                    page_size=2,
                    processed_paper_ids={"arxiv-2607.00002"},
                )
                second_universe_path = second_paths.universe_path
                self.assertIsNotNone(second_universe_path)
                assert second_universe_path is not None
                second_receipt_bytes = second_universe_path.read_bytes()
                second_candidates = json.loads(second_paths.json_path.read_text(encoding="utf-8"))
                second_pages = list(fetched_pages)

        expected_bounds = "submittedDate:[202607081800 TO 202607091759]"
        self.assertEqual(first_universe_path.name, "arxiv_applied_domain.universe.json")
        self.assertEqual(
            first_universe_path,
            root / "data" / "candidates" / "2026-07-10" / "arxiv_applied_domain.universe.json",
        )
        self.assertEqual(first_receipt_bytes, second_receipt_bytes)
        self.assertEqual(first_receipt["schema_version"], 1)
        self.assertEqual(first_receipt["listing_date"], "2026-07-10")
        self.assertEqual(first_receipt["submitted_at_start"], "2026-07-08T18:00:00Z")
        self.assertEqual(first_receipt["submitted_at_end"], "2026-07-09T17:59:59Z")
        self.assertEqual(first_receipt["schedule_kind"], "normal")
        self.assertEqual(first_receipt["timezone"], "America/New_York")
        self.assertEqual(first_receipt["preset"]["name"], "applied")
        self.assertEqual(first_receipt["preset"]["source"], "arxiv_applied_domain")
        self.assertRegex(first_receipt["preset"]["config_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(
            [(query["name"], query["raw_count"]) for query in first_receipt["queries"]],
            [("bio_medicine", 2), ("scientific_discovery", 2)],
        )
        self.assertTrue(
            all(len(query["query_text_sha256"]) == 64 for query in first_receipt["queries"])
        )
        self.assertEqual(first_receipt["deduplicated_count"], 3)
        self.assertEqual(first_receipt["eligible_count"], 2)
        self.assertEqual(
            first_receipt["papers"],
            [
                {
                    "paper_id": "arxiv-2607.00001",
                    "query_memberships": ["bio_medicine", "scientific_discovery"],
                    "exclusion_reason": None,
                },
                {
                    "paper_id": "arxiv-2607.00002",
                    "query_memberships": ["bio_medicine"],
                    "exclusion_reason": "prior_episode_use",
                },
                {
                    "paper_id": "arxiv-2607.00003",
                    "query_memberships": ["scientific_discovery"],
                    "exclusion_reason": None,
                },
            ],
        )
        canonical_rows = json.dumps(
            first_receipt["papers"], sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        self.assertEqual(first_receipt["candidate_id_rows_sha256"], hashlib.sha256(canonical_rows).hexdigest())
        self.assertEqual(
            [candidate["paper_id"] for candidate in first_candidates],
            ["arxiv-2607.00003", "arxiv-2607.00001"],
        )
        self.assertEqual(first_candidates, second_candidates)
        self.assertEqual(
            [(name, start, size) for name, start, size, _query in first_pages],
            [
                ("bio_medicine", 0, 1),
                ("bio_medicine", 1, 1),
                ("bio_medicine", 2, 1),
                ("scientific_discovery", 0, 1),
                ("scientific_discovery", 1, 1),
                ("scientific_discovery", 2, 1),
            ],
        )
        self.assertEqual(
            [(name, start, size) for name, start, size, _query in second_pages],
            [
                ("bio_medicine", 0, 2),
                ("bio_medicine", 2, 2),
                ("scientific_discovery", 0, 2),
                ("scientific_discovery", 2, 2),
            ],
        )
        self.assertTrue(all(expected_bounds in query for *_page, query in [*first_pages, *second_pages]))

    def test_announcement_batch_does_not_publish_after_duplicate_only_pagination_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            responses = [
                atom_with_entries([("2607.00001", ["q-bio.QM"])]),
                atom_with_entries([("2607.00001", ["q-bio.QM"])]),
            ]

            with (
                patch("paper_radio.discovery.arxiv.fetch_text", side_effect=responses),
                self.assertRaisesRegex(ArxivPaginationError, "contained no new paper IDs"),
            ):
                fetch_candidates_for_preset(
                    root,
                    small_preset(),
                    run_date="2026-07-12",
                    announcement_batch=announcement_batch(),
                    page_size=1,
                    processed_paper_ids=set(),
                )

            self.assertFalse(
                (root / "data" / "candidates" / "2026-07-12" / "arxiv_applied_domain.json").exists()
            )
            self.assertFalse(
                (root / "data" / "candidates" / "2026-07-12" / "arxiv_applied_domain.md").exists()
            )
            self.assertFalse(
                (
                    root
                    / "data"
                    / "candidates"
                    / "2026-07-10"
                    / "arxiv_applied_domain.universe.json"
                ).exists()
            )

    def test_announcement_batch_staging_failure_leaves_first_generation_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            responses = [
                atom_with_entries([("2607.00001", ["q-bio.QM", "cs.CL"])]),
                EMPTY_ATOM,
            ]

            with (
                patch("paper_radio.discovery.arxiv.fetch_text", side_effect=responses),
                patch(
                    "paper_radio.records.candidates.os.fsync",
                    side_effect=OSError("injected announcement staging failure"),
                ),
                self.assertRaisesRegex(OSError, "injected announcement staging failure"),
            ):
                fetch_candidates_for_preset(
                    root,
                    small_preset(),
                    run_date="2026-07-12",
                    announcement_batch=announcement_batch(),
                    page_size=1,
                    processed_paper_ids=set(),
                )

            self.assertEqual(list((root / "data" / "candidates").rglob("*.*")), [])


if __name__ == "__main__":
    unittest.main()
