from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
PAPERS_DIR = DATA_DIR / "papers"
REVIEWS_DIR = DATA_DIR / "reviews"
AGENT_JOBS_DIRNAME = "agent_jobs"
JOB_MANIFESTS_DIRNAME = f"{AGENT_JOBS_DIRNAME}/manifests"
JOB_SCHEMAS_DIRNAME = f"{AGENT_JOBS_DIRNAME}/schemas"
AGENT_JOBS_DIR = PROJECT_ROOT / AGENT_JOBS_DIRNAME
JOB_MANIFESTS_DIR = PROJECT_ROOT / JOB_MANIFESTS_DIRNAME
SCHEMAS_DIR = PROJECT_ROOT / JOB_SCHEMAS_DIRNAME
EPISODES_DIR = PROJECT_ROOT / "episodes"

TRIAGE_SCHEMA_PATH = f"{JOB_SCHEMAS_DIRNAME}/triage-record.schema.json"
REVIEW_SCHEMA_PATH = f"{JOB_SCHEMAS_DIRNAME}/review-record.schema.json"
SOURCE_DOSSIER_SCHEMA_PATH = f"{JOB_SCHEMAS_DIRNAME}/source-dossier.schema.json"
MEMORY_UPDATE_SCHEMA_PATH = f"{JOB_SCHEMAS_DIRNAME}/memory-update.schema.json"

AUDIO_FORMAT = "Deep Dive"
AUDIO_LENGTH = "Long"
AUDIO_LANGUAGE = "English"
AUDIO_PROMPT = (
    "Generate an extended, rigorous research conversation for a serious technical listener. Focus on claim versus "
    "evidence, baseline quality, missing ablations, evaluation cleanliness, and what would make the result more "
    "credible. Keep the tone concrete and critical without inventing facts beyond the provided sources."
)

STATUS_VALUES = (
    "not_started",
    "ingested",
    "triaged",
    "review_queued",
    "review_ready",
    "episode_planned",
    "source_dossier_queued",
    "source_dossier_ready",
    "notebooklm_bundle_ready",
    "audio_requested",
    "audio_ready",
    "failed",
    "manual_action_required",
)
