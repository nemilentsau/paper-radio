import unittest

from paper_radio.episodes.audio_review import validate_audio_review_record


def valid_record() -> dict[str, object]:
    return {
        "episode_id": "episode-2026-05-12-01",
        "episode_path": "episodes/2026-05-12/01_peft",
        "reviewed_at": "",
        "notebooklm_format": "Deep Dive",
        "notebooklm_length": "Long",
        "status": "needs_review",
        "overall_score": None,
        "factuality_score": None,
        "listening_score": None,
        "what_worked": [],
        "what_did_not_work": [],
        "factuality_notes": [],
        "source_dossier_followups": [],
        "next_episode_lessons": [],
        "created_at": "2026-05-21",
    }


class AudioReviewTest(unittest.TestCase):
    def test_validate_audio_review_accepts_score_boundaries(self):
        record = valid_record()
        record["overall_score"] = 0
        record["factuality_score"] = 10
        record["listening_score"] = 5.5

        errors = validate_audio_review_record(record, "episode-2026-05-12-01")

        self.assertEqual(errors, [])

    def test_validate_audio_review_rejects_scores_outside_boundaries(self):
        low_record = valid_record()
        low_record["overall_score"] = -0.1
        high_record = valid_record()
        high_record["overall_score"] = 10.1

        low_errors = validate_audio_review_record(low_record, "episode-2026-05-12-01")
        high_errors = validate_audio_review_record(high_record, "episode-2026-05-12-01")

        self.assertTrue(any("overall_score" in error for error in low_errors))
        self.assertTrue(any("overall_score" in error for error in high_errors))

    def test_validate_audio_review_rejects_invalid_status_and_non_list_notes(self):
        record = valid_record()
        record["status"] = "done"
        record["what_worked"] = "good pacing"

        errors = validate_audio_review_record(record, "episode-2026-05-12-01")

        self.assertTrue(any("invalid status" in error for error in errors))
        self.assertTrue(any("what_worked" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
