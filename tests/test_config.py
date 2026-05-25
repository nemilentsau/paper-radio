import unittest

from paper_radio.core.config import (
    AGENT_JOBS_DIR,
    AUDIO_FORMAT,
    AUDIO_LANGUAGE,
    AUDIO_LENGTH,
    DATA_DIR,
    EPISODES_DIR,
    JOB_MANIFESTS_DIR,
    PROJECT_ROOT,
    SCHEMAS_DIR,
    STATUS_VALUES,
)


class ConfigTest(unittest.TestCase):
    def test_project_directories_are_repo_local(self):
        self.assertEqual(DATA_DIR, PROJECT_ROOT / "data")
        self.assertEqual(AGENT_JOBS_DIR, PROJECT_ROOT / "agent_jobs")
        self.assertEqual(JOB_MANIFESTS_DIR, PROJECT_ROOT / "agent_jobs" / "manifests")
        self.assertEqual(SCHEMAS_DIR, PROJECT_ROOT / "agent_jobs" / "schemas")
        self.assertEqual(EPISODES_DIR, PROJECT_ROOT / "episodes")

    def test_notebooklm_audio_defaults_match_reference_pipeline(self):
        self.assertEqual(AUDIO_FORMAT, "Deep Dive")
        self.assertEqual(AUDIO_LENGTH, "Long")
        self.assertEqual(AUDIO_LANGUAGE, "English")

    def test_status_values_cover_daily_paper_radio_flow(self):
        self.assertIn("candidate", STATUS_VALUES)
        self.assertIn("ingested", STATUS_VALUES)
        self.assertIn("shortlisted", STATUS_VALUES)
        self.assertIn("review_ready", STATUS_VALUES)
        self.assertIn("source_dossier_ready", STATUS_VALUES)
        self.assertIn("notebooklm_bundle_ready", STATUS_VALUES)
        self.assertIn("audio_ready", STATUS_VALUES)


if __name__ == "__main__":
    unittest.main()
