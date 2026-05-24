import tempfile
import unittest
from pathlib import Path

from paper_radio.core.io import load_jsonl, read_json, write_jsonl
from paper_radio.episodes.angles import (
    build_angle_history_context,
    episode_angle_path,
    series_angle_index_path,
    upsert_episode_angle_index,
    write_episode_angle_file,
)


def source_job(episode_id: str, slug: str) -> dict[str, object]:
    return {
        "job_id": f"{episode_id}-dossier",
        "kind": "source_dossier",
        "episode_id": episode_id,
        "title": "Frontier ML roundup",
        "episode_type": "frontier_ml_roundup",
        "paper_ids": ["arxiv-2604.01694"],
        "output_path": f"episodes/2026-05-12/{slug}/script.json",
        "bundle_output_path": f"episodes/2026-05-12/{slug}/notebooklm_bundle/research_dossier.md",
    }


def angle_output(lead_angle: str) -> dict[str, object]:
    return {
        "episode_angle": {
            "lead_angle": lead_angle,
            "brief_summary": (
                "This compact episode summary captures the editorial frame so future runs can compare "
                "continuity against novelty without rereading every full dossier."
            ),
            "secondary_angles": ["baseline pressure"],
            "angle_reuse_decision": "extend",
            "prior_episode_ids": ["episode-2026-05-10-01-prior"],
            "selection_rationale": (
                "The selected angle is the most honest frame because it is directly supported by the review "
                "records and gives the episode a sharper comparison axis than novelty for novelty's sake."
            ),
            "supporting_papers": ["arxiv-2604.01694"],
            "what_to_vary_next_time": ["Look for a different lead only when the batch genuinely supports it."],
        }
    }


class EpisodeAnglesTest(unittest.TestCase):
    def test_angle_sidecar_and_index_are_idempotent_history_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prior_job = source_job("episode-2026-05-10-01-prior", "01_prior")
            current_job = source_job("episode-2026-05-12-01-current", "01_current")

            write_episode_angle_file(root, prior_job, angle_output("Prior interface angle"))
            upsert_episode_angle_index(root, prior_job, angle_output("Prior interface angle"))
            upsert_episode_angle_index(root, current_job, angle_output("Current hidden-interface angle"))
            write_episode_angle_file(root, prior_job, angle_output("Updated prior interface angle"))
            upsert_episode_angle_index(root, prior_job, angle_output("Updated prior interface angle"))

            sidecar = read_json(episode_angle_path(root, prior_job))
            rows = load_jsonl(series_angle_index_path(root))
            context = build_angle_history_context(root, current_job)

            self.assertEqual(sidecar["lead_angle"], "Updated prior interface angle")
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["lead_angle"], "Updated prior interface angle")
            self.assertIn("Updated prior interface angle", context)
            self.assertNotIn("Current hidden-interface angle", context)
            self.assertIn("Reusing, extending, rotating, or hybridizing", context)

    def test_angle_history_sorts_only_real_iso_dates_as_recent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current_job = source_job("episode-2026-05-13-01-current", "01_current")
            write_jsonl(
                series_angle_index_path(root),
                [
                    {
                        "episode_id": "episode-invalid-path",
                        "episode_type": "frontier_ml_roundup",
                        "episode_path": "episodes/seri-01-aa/01_invalid",
                        "lead_angle": "Invalid path should not sort as a date",
                        "brief_summary": "Invalid date-looking paths should stay below real dated episode paths.",
                        "secondary_angles": [],
                        "angle_reuse_decision": "rotate",
                        "prior_episode_ids": [],
                        "what_to_vary_next_time": [],
                    },
                    {
                        "episode_id": "episode-2026-05-12-01-real",
                        "episode_type": "frontier_ml_roundup",
                        "episode_path": "episodes/2026-05-12/01_real",
                        "lead_angle": "Real dated path",
                        "brief_summary": "Real ISO date paths should drive recent-angle sorting.",
                        "secondary_angles": [],
                        "angle_reuse_decision": "extend",
                        "prior_episode_ids": [],
                        "what_to_vary_next_time": [],
                    },
                ],
            )

            context = build_angle_history_context(root, current_job)

            self.assertLess(context.index("Real dated path"), context.index("Invalid path should not sort as a date"))


if __name__ == "__main__":
    unittest.main()
