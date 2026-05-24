import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.triage.promotion import normalize_triage_decision, promote_triage_results


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def candidate_record(paper_id: str, source_id: str, title: str) -> dict[str, object]:
    return {
        "paper_id": paper_id,
        "source": "arxiv",
        "source_id": source_id,
        "title": title,
        "authors": ["Ada Lovelace", "Grace Hopper"],
        "author_affiliations": ["Trusted AI Lab"],
        "abstract": "A compact abstract for triage promotion.",
        "published_at": "2026-05-11T17:49:43Z",
        "updated_at": "2026-05-11T17:49:43Z",
        "categories": ["cs.LG"],
        "pdf_url": f"https://arxiv.org/pdf/{source_id}",
        "abs_url": f"https://arxiv.org/abs/{source_id}",
        "source_types": ["arxiv_recent"],
        "status": "candidate",
        "trusted_orgs": ["Trusted AI Lab"],
        "decision": "untriaged",
    }


def triage_record(
    paper_id: str,
    title: object,
    *,
    decision: str = "advance_to_review",
    research_score: object = 7.0,
    podcast_score: object = 8.0,
    rationale: str = "The paper has enough concrete evidence and podcast value for selected triage.",
) -> dict[str, object]:
    return {
        "paper_id": paper_id,
        "title": str(title),
        "core_claim": "The paper makes a concrete claim that can be compared against evidence.",
        "triage_rationale": rationale,
        "topic_tags": ["agent-evaluation"],
        "likely_red_flags": ["Abstract-only evidence may hide benchmark or deployment gaps."],
        "research_score_estimate": research_score,
        "podcast_score_estimate": podcast_score,
        "decision": decision,
    }


class TriagePromotionTest(unittest.TestCase):
    def test_normalize_triage_decision_accepts_agent_variants(self):
        self.assertEqual(normalize_triage_decision("queue"), "queue_for_review")
        self.assertEqual(normalize_triage_decision("Queue for Review"), "queue_for_review")
        self.assertEqual(normalize_triage_decision("advance-to-review"), "advance_to_review")
        self.assertEqual(normalize_triage_decision("reject"), "skip")

    def test_promote_triage_results_writes_selected_candidates_as_triaged_papers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            selected = candidate_record(
                "arxiv-2605.10912",
                "2605.10912",
                "WildClawBench: A Benchmark for Real-World, Long-Horizon Agent Evaluation",
            )
            skipped = candidate_record(
                "arxiv-2605.10916",
                "2605.10916",
                "Confidence-Guided Diffusion Augmentation",
            )
            write_jsonl(
                root / "agent_jobs" / "manifests" / "triage.jsonl",
                [
                    {
                        "job_id": "triage-arxiv-2605.10912",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.10912",
                        "candidate": selected,
                    },
                    {
                        "job_id": "triage-arxiv-2605.10916",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.10916",
                        "candidate": skipped,
                    },
                ],
            )
            write_json(
                root / "data" / "triage" / "arxiv-2605.10912.json",
                triage_record(
                    "arxiv-2605.10912",
                    selected["title"],
                    decision="queue",
                    research_score=7.4,
                    podcast_score=8.6,
                    rationale="Long-horizon agent benchmark with strong podcast value.",
                ),
            )
            write_json(
                root / "data" / "triage" / "arxiv-2605.10916.json",
                triage_record("arxiv-2605.10916", skipped["title"], decision="skip"),
            )

            result = promote_triage_results(root)

            self.assertEqual(result.promoted_paper_ids, ["arxiv-2605.10912"])
            self.assertEqual(result.skipped_paper_ids, ["arxiv-2605.10916"])
            self.assertEqual(result.unrecognized_paper_ids, [])
            self.assertEqual(result.duplicate_paper_ids, [])
            selected_json = root / "data" / "papers" / "arxiv-2605.10912.json"
            skipped_json = root / "data" / "papers" / "arxiv-2605.10916.json"
            data = json.loads(selected_json.read_text(encoding="utf-8"))
            markdown = (root / "data" / "papers" / "arxiv-2605.10912.md").read_text(encoding="utf-8")
            self.assertEqual(data["status"], "triaged")
            self.assertEqual(data["source_types"], ["arxiv_recent"])
            self.assertEqual(data["trusted_orgs"], ["Trusted AI Lab"])
            self.assertEqual(data["triage_decision"], "queue_for_review")
            self.assertEqual(data["triage_rationale"], "Long-horizon agent benchmark with strong podcast value.")
            self.assertEqual(data["research_score_estimate"], 7.4)
            self.assertEqual(data["podcast_score_estimate"], 8.6)
            self.assertEqual(data["abs_url"], "https://arxiv.org/abs/2605.10912")
            self.assertIn("# WildClawBench", markdown)
            self.assertIn("Long-horizon agent benchmark with strong podcast value.", markdown)
            self.assertFalse(skipped_json.exists())

    def test_promote_triage_results_requires_candidate_for_selected_paper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_jsonl(root / "agent_jobs" / "manifests" / "triage.jsonl", [])
            write_json(
                root / "data" / "triage" / "arxiv-2605.10912.json",
                triage_record("arxiv-2605.10912", "WildClawBench"),
            )

            with self.assertRaisesRegex(RuntimeError, "No triage job candidate"):
                promote_triage_results(root)

    def test_promote_triage_results_rejects_missing_selected_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            selected = candidate_record("arxiv-2605.10912", "2605.10912", "Selected")
            write_jsonl(
                root / "agent_jobs" / "manifests" / "triage.jsonl",
                [
                    {
                        "job_id": "triage-arxiv-2605.10912",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.10912",
                        "candidate": selected,
                    }
                ],
            )
            write_json(
                root / "data" / "triage" / "arxiv-2605.10912.json",
                triage_record(
                    "arxiv-2605.10912",
                    "Selected",
                    research_score=None,
                    podcast_score=8.0,
                    rationale="The paper is selected but the score is missing.",
                ),
            )

            with self.assertRaisesRegex(RuntimeError, "invalid 0-10 score"):
                promote_triage_results(root)

    def test_promote_triage_results_rejects_placeholder_selected_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            selected = candidate_record("arxiv-2605.10912", "2605.10912", "Selected")
            write_jsonl(
                root / "agent_jobs" / "manifests" / "triage.jsonl",
                [
                    {
                        "job_id": "triage-arxiv-2605.10912",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.10912",
                        "candidate": selected,
                    }
                ],
            )
            write_json(
                root / "data" / "triage" / "arxiv-2605.10912.json",
                triage_record("arxiv-2605.10912", "Selected", rationale="placeholder"),
            )

            with self.assertRaisesRegex(RuntimeError, "placeholder field"):
                promote_triage_results(root)

    def test_promote_triage_results_can_filter_to_current_paper_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            selected = candidate_record("arxiv-2605.10912", "2605.10912", "Selected")
            stale = candidate_record("arxiv-2605.10933", "2605.10933", "Stale")
            write_jsonl(
                root / "agent_jobs" / "manifests" / "triage.jsonl",
                [
                    {
                        "job_id": "triage-arxiv-2605.10912",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.10912",
                        "candidate": selected,
                    },
                    {
                        "job_id": "triage-arxiv-2605.10933",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.10933",
                        "candidate": stale,
                    },
                ],
            )
            write_json(
                root / "data" / "triage" / "arxiv-2605.10912.json",
                triage_record("arxiv-2605.10912", selected["title"], rationale="Selected for this run."),
            )
            stale_triage_path = root / "data" / "triage" / "arxiv-2605.10933.json"
            stale_triage_path.parent.mkdir(parents=True, exist_ok=True)
            stale_triage_path.write_text("{not valid json", encoding="utf-8")

            result = promote_triage_results(root, paper_ids=["arxiv-2605.10912"])

            self.assertEqual(result.promoted_paper_ids, ["arxiv-2605.10912"])
            self.assertEqual(result.duplicate_paper_ids, [])
            self.assertTrue((root / "data" / "papers" / "arxiv-2605.10912.json").exists())
            self.assertFalse((root / "data" / "papers" / "arxiv-2605.10933.json").exists())

    def test_promote_triage_results_rejects_missing_requested_triage_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_jsonl(
                root / "agent_jobs" / "manifests" / "triage.jsonl",
                [
                    {
                        "job_id": "triage-arxiv-2605.10912",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.10912",
                        "candidate": candidate_record("arxiv-2605.10912", "2605.10912", "Selected"),
                    }
                ],
            )

            with self.assertRaisesRegex(RuntimeError, "Missing triage records"):
                promote_triage_results(root, paper_ids=["arxiv-2605.10912"])

    def test_promote_triage_results_reports_corrupt_triage_path_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            triage_path = root / "data" / "triage" / "arxiv-2605.10912.json"
            triage_path.parent.mkdir(parents=True)
            triage_path.write_text("{not valid json", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Invalid triage JSON"):
                promote_triage_results(root)

    def test_promote_triage_results_skips_papers_used_in_previous_episodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            duplicate = candidate_record(
                "arxiv-2605.20176",
                "2605.20176",
                "ClinSeekAgent",
            )
            write_json(
                root / "episodes" / "2026-05-20" / "01_frontier_ml_roundup" / "manifest.json",
                {
                    "episode_id": "episode-2026-05-20-01-frontier-ml-roundup",
                    "paper_ids": ["arxiv-2605.20176"],
                },
            )
            write_jsonl(
                root / "agent_jobs" / "manifests" / "triage.jsonl",
                [
                    {
                        "job_id": "triage-arxiv-2605.20176",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.20176",
                        "candidate": duplicate,
                    },
                ],
            )
            write_json(
                root / "data" / "triage" / "arxiv-2605.20176.json",
                triage_record("arxiv-2605.20176", duplicate["title"], rationale="Looks relevant, but it already ran."),
            )

            result = promote_triage_results(root, paper_ids=["arxiv-2605.20176"])

            self.assertEqual(result.promoted_paper_ids, [])
            self.assertEqual(result.duplicate_paper_ids, ["arxiv-2605.20176"])
            self.assertFalse((root / "data" / "papers" / "arxiv-2605.20176.json").exists())

    def test_promote_triage_results_can_exclude_current_episode_from_duplicate_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper = candidate_record(
                "arxiv-2605.20176",
                "2605.20176",
                "ClinSeekAgent",
            )
            write_json(
                root / "episodes" / "2026-05-20" / "02_applied_domain_llm_roundup" / "manifest.json",
                {
                    "episode_id": "episode-2026-05-20-02-applied-domain-llm-roundup",
                    "paper_ids": ["arxiv-2605.20176"],
                },
            )
            write_jsonl(
                root / "agent_jobs" / "manifests" / "triage.jsonl",
                [
                    {
                        "job_id": "triage-arxiv-2605.20176",
                        "kind": "triage",
                        "paper_id": "arxiv-2605.20176",
                        "candidate": paper,
                    },
                ],
            )
            write_json(
                root / "data" / "triage" / "arxiv-2605.20176.json",
                triage_record("arxiv-2605.20176", paper["title"], rationale="Regenerating the same episode."),
            )

            result = promote_triage_results(
                root,
                paper_ids=["arxiv-2605.20176"],
                exclude_episode_path=Path("episodes/2026-05-20/02_applied_domain_llm_roundup"),
            )

            self.assertEqual(result.promoted_paper_ids, ["arxiv-2605.20176"])
            self.assertEqual(result.duplicate_paper_ids, [])
            self.assertTrue((root / "data" / "papers" / "arxiv-2605.20176.json").exists())


if __name__ == "__main__":
    unittest.main()
