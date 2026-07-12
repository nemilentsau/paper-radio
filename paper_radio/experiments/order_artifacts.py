import json
import math
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.experiments.order_inputs import sha256_file

EPISODE_RELATIVE_ROOT = Path("episodes/2026-07-10/01_frontier_ml_roundup")
SHORTLIST_RELATIVE_PATH = Path("data/triage/shortlists/2026-07-10/arxiv.json")
REQUIRED_EPISODE_ARTIFACTS = (
    "episode_selection.json",
    "manifest.json",
    "memory_card_selection.json",
    "script.json",
    "episode_angle.json",
    "notebooklm_bundle/research_dossier.md",
    "notebooklm_bundle/HANDOFF.md",
    "research_ideas.json",
    "research_ideas.md",
    "memory_note.md",
    "memory_update.json",
)
EXPECTED_CODEX_MODEL = "gpt-5.6-sol"


@dataclass(frozen=True)
class ArmArtifactIndex:
    arm_name: str
    arm_root: str
    valid: bool
    invalid_reasons: tuple[str, ...]
    shortlist_paper_ids: tuple[str, ...]
    reviewed_paper_ids: tuple[str, ...]
    episode_paper_ids: tuple[str, ...]
    file_hashes: dict[str, str]
    source_hashes: dict[str, dict[str, str]]
    review_paths: dict[str, str]
    usage: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return {
            "arm_name": self.arm_name,
            "arm_root": self.arm_root,
            "valid": self.valid,
            "invalid_reasons": list(self.invalid_reasons),
            "shortlist_paper_ids": list(self.shortlist_paper_ids),
            "reviewed_paper_ids": list(self.reviewed_paper_ids),
            "episode_paper_ids": list(self.episode_paper_ids),
            "file_hashes": dict(sorted(self.file_hashes.items())),
            "source_hashes": {
                paper_id: dict(sorted(hashes.items()))
                for paper_id, hashes in sorted(self.source_hashes.items())
            },
            "review_paths": dict(sorted(self.review_paths.items())),
            "usage": self.usage,
        }


def _path_has_symlink(root: Path, path: Path) -> bool:
    current = path
    resolved_root = root.resolve()
    while current != resolved_root:
        if current.is_symlink():
            return True
        if current.parent == current:
            break
        current = current.parent
    return False


def _safe_existing_file(root: Path, relative: object, label: str) -> Path:
    path_value = Path(str(relative))
    if path_value.is_absolute():
        raise ValueError(f"{label} must be relative to the arm root")
    path = root / path_value
    try:
        resolved = path.resolve(strict=False)
        resolved.relative_to(root.resolve())
    except (OSError, ValueError) as error:
        raise ValueError(f"{label} escapes arm root: {path_value.as_posix()}") from error
    if _path_has_symlink(root, path):
        raise ValueError(f"{label} must not be a symlink: {path_value.as_posix()}")
    if not path.is_file():
        raise ValueError(f"{label} is missing: {path_value.as_posix()}")
    return path


def _read_json_object(path: Path, label: str) -> dict[str, Any]:
    try:
        loaded: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"{label} is not readable JSON: {error}") from error
    if not isinstance(loaded, dict):
        raise ValueError(f"{label} must be a JSON object")
    return loaded


def _paper_ids_from_items(value: object, label: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a nonempty list")
    paper_ids: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ValueError(f"{label}[{index}] must be an object")
        paper_id = item.get("paper_id")
        if isinstance(paper_id, bool) or not isinstance(paper_id, str) or not paper_id.strip():
            raise ValueError(f"{label}[{index}].paper_id must be a nonempty string")
        paper_ids.append(paper_id.strip())
    if len(set(paper_ids)) != len(paper_ids):
        raise ValueError(f"{label} must not contain duplicate paper IDs")
    return tuple(paper_ids)


def _paper_ids_from_manifest(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError("episode manifest paper_ids must be a nonempty list")
    paper_ids: list[str] = []
    for index, paper_id in enumerate(value):
        if isinstance(paper_id, bool) or not isinstance(paper_id, str) or not paper_id.strip():
            raise ValueError(f"episode manifest paper_ids[{index}] must be a nonempty string")
        paper_ids.append(paper_id.strip())
    if len(set(paper_ids)) != len(paper_ids):
        raise ValueError("episode manifest paper_ids must not contain duplicates")
    return tuple(paper_ids)


def _nonnegative_int_mapping(value: object, label: str) -> dict[str, int]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    normalized: dict[str, int] = {}
    for key, counter in value.items():
        if not isinstance(key, str) or not key:
            raise ValueError(f"{label} keys must be nonempty strings")
        if isinstance(counter, bool) or not isinstance(counter, int) or counter < 0:
            raise ValueError(f"{label}.{key} must be a nonnegative integer")
        normalized[key] = counter
    return normalized


def _nonnegative_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or float(value) < 0:
        raise ValueError(f"{label} must be a nonnegative number")
    return float(value)


def _token_stage_mapping(value: object, label: str) -> dict[str, dict[str, int]]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    normalized: dict[str, dict[str, int]] = {}
    for stage, tokens in value.items():
        if not isinstance(stage, str) or not stage:
            raise ValueError(f"{label} keys must be nonempty strings")
        normalized[stage] = _nonnegative_int_mapping(tokens, f"{label}.{stage}")
    return normalized


def _elapsed_stage_mapping(value: object, label: str) -> dict[str, float]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    normalized: dict[str, float] = {}
    for stage, elapsed in value.items():
        if not isinstance(stage, str) or not stage:
            raise ValueError(f"{label} keys must be nonempty strings")
        normalized[stage] = _nonnegative_float(elapsed, f"{label}.{stage}")
    return normalized


def _load_usage_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            loaded: Any = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"usage.jsonl line {line_number} is invalid JSON: {error}") from error
        if not isinstance(loaded, dict):
            raise ValueError(f"usage.jsonl line {line_number} must be an object")
        rows.append(loaded)
    if not rows:
        raise ValueError("usage.jsonl must contain at least one row")
    return rows


def _validate_usage(
    root: Path,
    cli_result: dict[str, object],
    file_hashes: dict[str, str],
    reasons: list[str],
) -> dict[str, object]:
    cli_usage = cli_result.get("agent_usage")
    if not isinstance(cli_usage, dict):
        reasons.append("CLI result is missing agent_usage")
        return {}
    summary_relative = cli_usage.get("summary_path")
    try:
        summary_path = _safe_existing_file(root, summary_relative, "agent_usage.summary_path")
        summary = _read_json_object(summary_path, "agent usage summary")
        file_hashes[summary_path.relative_to(root).as_posix()] = sha256_file(summary_path)
    except ValueError as error:
        reasons.append(str(error))
        return dict(cli_usage)

    if summary.get("run_id") != cli_usage.get("run_id"):
        reasons.append("agent usage run_id differs between CLI and summary")
    for field in ("failed_call_count", "reused_call_count", "missing_usage_call_count"):
        if summary.get(field) != 0:
            reasons.append(f"agent usage {field} must be zero, got {summary.get(field)!r}")
    call_count = summary.get("call_count")
    if isinstance(call_count, bool) or not isinstance(call_count, int) or call_count <= 0:
        reasons.append(f"agent usage call_count must be a positive integer, got {call_count!r}")
        call_count = 0
    for field in ("executed_call_count", "captured_usage_call_count"):
        if summary.get(field) != call_count:
            reasons.append(f"agent usage {field} must equal call_count {call_count}, got {summary.get(field)!r}")

    usage_relative = summary.get("usage_log_path")
    try:
        usage_path = _safe_existing_file(root, usage_relative, "agent usage usage_log_path")
        rows = _load_usage_rows(usage_path)
        file_hashes[usage_path.relative_to(root).as_posix()] = sha256_file(usage_path)
    except ValueError as error:
        reasons.append(str(error))
        return summary
    if len(rows) != call_count:
        reasons.append(f"usage row count must equal call_count {call_count}, got {len(rows)}")

    totals: dict[str, int] = {}
    tokens_by_stage: dict[str, dict[str, int]] = {}
    elapsed_total = 0.0
    elapsed_by_stage: dict[str, float] = {}
    jobs: list[dict[str, object]] = []
    for index, row in enumerate(rows):
        label = f"usage row {index}"
        if row.get("run_id") != summary.get("run_id"):
            reasons.append(
                f"{label} row run_id differs from summary: {row.get('run_id')!r}"
            )
        if row.get("agent") != "codex":
            reasons.append(f"{label} agent must be codex, got {row.get('agent')!r}")
        if row.get("model") != EXPECTED_CODEX_MODEL:
            reasons.append(f"{label} model must be {EXPECTED_CODEX_MODEL}, got {row.get('model')!r}")
        if row.get("status") != "executed":
            reasons.append(f"{label} status must be executed, got {row.get('status')!r}")
        if row.get("usage_status") != "captured":
            reasons.append(f"{label} usage_status must be captured, got {row.get('usage_status')!r}")
        if row.get("returncode") != 0:
            reasons.append(f"{label} returncode must be zero, got {row.get('returncode')!r}")
        try:
            usage = _nonnegative_int_mapping(row.get("usage"), f"{label}.usage")
        except ValueError as error:
            reasons.append(str(error))
            usage = {}
        for key, value in usage.items():
            totals[key] = totals.get(key, 0) + value
        stage = row.get("stage")
        if not isinstance(stage, str) or not stage:
            reasons.append(f"{label}.stage must be a nonempty string")
            stage = "invalid"
        stage_tokens = tokens_by_stage.setdefault(stage, {})
        for key, value in usage.items():
            stage_tokens[key] = stage_tokens.get(key, 0) + value
        try:
            elapsed = _nonnegative_float(row.get("elapsed_seconds"), f"{label}.elapsed_seconds")
        except ValueError as error:
            reasons.append(str(error))
            elapsed = 0.0
        elapsed_total += elapsed
        elapsed_by_stage[stage] = elapsed_by_stage.get(stage, 0.0) + elapsed
        jobs.append(
            {
                "run_id": row.get("run_id"),
                "job_id": row.get("job_id"),
                "kind": row.get("kind"),
                "stage": stage,
                "agent": row.get("agent"),
                "model": row.get("model"),
                "status": row.get("status"),
                "usage_status": row.get("usage_status"),
                "returncode": row.get("returncode"),
                "elapsed_seconds": elapsed,
                "usage": usage,
            }
        )
        for path_field in ("raw_stdout_path", "raw_stderr_path"):
            try:
                raw_path = _safe_existing_file(root, row.get(path_field), f"{label}.{path_field}")
            except ValueError as error:
                reasons.append(str(error))
                continue
            file_hashes[raw_path.relative_to(root).as_posix()] = sha256_file(raw_path)
    try:
        summary_totals = _nonnegative_int_mapping(summary.get("token_usage_totals"), "token_usage_totals")
        if totals != summary_totals:
            reasons.append(f"token_usage_totals do not equal summed usage rows: {summary_totals!r} != {totals!r}")
    except ValueError as error:
        reasons.append(str(error))
    try:
        summary_by_stage = _token_stage_mapping(
            summary.get("token_usage_by_stage"), "token_usage_by_stage"
        )
        if tokens_by_stage != summary_by_stage:
            reasons.append(
                "token_usage_by_stage does not equal usage rows: "
                f"{summary_by_stage!r} != {tokens_by_stage!r}"
            )
    except ValueError as error:
        reasons.append(str(error))
    try:
        summary_elapsed = _nonnegative_float(
            summary.get("elapsed_seconds_total"), "elapsed_seconds_total"
        )
        if not math.isclose(elapsed_total, summary_elapsed, rel_tol=1e-12, abs_tol=1e-9):
            reasons.append(
                f"elapsed_seconds_total does not equal usage rows: {summary_elapsed!r} != {elapsed_total!r}"
            )
    except ValueError as error:
        reasons.append(str(error))
    try:
        summary_elapsed_by_stage = _elapsed_stage_mapping(
            summary.get("elapsed_seconds_by_stage"), "elapsed_seconds_by_stage"
        )
        stages = set(elapsed_by_stage) | set(summary_elapsed_by_stage)
        if any(
            not math.isclose(
                elapsed_by_stage.get(stage, -1.0),
                summary_elapsed_by_stage.get(stage, -1.0),
                rel_tol=1e-12,
                abs_tol=1e-9,
            )
            for stage in stages
        ):
            reasons.append(
                "elapsed_seconds_by_stage does not equal usage rows: "
                f"{summary_elapsed_by_stage!r} != {elapsed_by_stage!r}"
            )
    except ValueError as error:
        reasons.append(str(error))
    validated_summary = dict(summary)
    validated_summary["jobs"] = jobs
    return validated_summary


def build_artifact_index(
    arm_name: str,
    arm_root: Path,
    *,
    cli_result: dict[str, object],
) -> ArmArtifactIndex:
    root = arm_root.resolve()
    reasons: list[str] = []
    file_hashes: dict[str, str] = {}
    source_hashes: dict[str, dict[str, str]] = {}
    review_paths: dict[str, str] = {}
    shortlist_ids: tuple[str, ...] = ()
    reviewed_ids: list[str] = []
    episode_ids: tuple[str, ...] = ()

    try:
        shortlist_path = _safe_existing_file(root, SHORTLIST_RELATIVE_PATH, "shortlist")
        shortlist = _read_json_object(shortlist_path, "shortlist")
        shortlist_ids = _paper_ids_from_items(shortlist.get("selected_papers"), "shortlist selected_papers")
        file_hashes[SHORTLIST_RELATIVE_PATH.as_posix()] = sha256_file(shortlist_path)
    except ValueError as error:
        reasons.append(str(error))

    for paper_id in shortlist_ids:
        pdf_relative = Path("data/papers/pdfs") / f"{paper_id}.pdf"
        fulltext_relative = Path("data/papers/fulltext") / f"{paper_id}.txt"
        review_relative = Path("data/reviews") / f"{paper_id}.json"
        paper_hashes: dict[str, str] = {}
        paper_valid = True
        for key, relative in (("pdf", pdf_relative), ("fulltext", fulltext_relative)):
            try:
                source_path = _safe_existing_file(root, relative, f"{paper_id} {key}")
                digest = sha256_file(source_path)
                file_hashes[relative.as_posix()] = digest
                paper_hashes[key] = digest
            except ValueError as error:
                reasons.append(str(error))
                paper_valid = False
        try:
            review_path = _safe_existing_file(root, review_relative, f"{paper_id} review")
            review = _read_json_object(review_path, f"{paper_id} review")
            if review.get("paper_id") != paper_id:
                reasons.append(f"{paper_id} review paper_id mismatch: {review.get('paper_id')!r}")
                paper_valid = False
            file_hashes[review_relative.as_posix()] = sha256_file(review_path)
            review_paths[paper_id] = review_relative.as_posix()
        except ValueError as error:
            reasons.append(str(error))
            paper_valid = False
        if paper_hashes:
            source_hashes[paper_id] = paper_hashes
        if paper_valid:
            reviewed_ids.append(paper_id)

    for relative_text in REQUIRED_EPISODE_ARTIFACTS:
        relative = EPISODE_RELATIVE_ROOT / relative_text
        try:
            artifact = _safe_existing_file(root, relative, f"episode artifact {relative_text}")
            file_hashes[relative.as_posix()] = sha256_file(artifact)
        except ValueError as error:
            reasons.append(str(error))
    manifest_relative = EPISODE_RELATIVE_ROOT / "manifest.json"
    try:
        manifest_path = _safe_existing_file(root, manifest_relative, "episode manifest")
        manifest = _read_json_object(manifest_path, "episode manifest")
        episode_ids = _paper_ids_from_manifest(manifest.get("paper_ids"))
        unknown_ids = sorted(set(episode_ids) - set(shortlist_ids))
        if unknown_ids:
            reasons.append(f"episode manifest contains papers outside shortlist: {', '.join(unknown_ids)}")
    except ValueError as error:
        reasons.append(str(error))

    usage = _validate_usage(root, cli_result, file_hashes, reasons)
    return ArmArtifactIndex(
        arm_name=arm_name,
        arm_root=str(root),
        valid=not reasons,
        invalid_reasons=tuple(reasons),
        shortlist_paper_ids=shortlist_ids,
        reviewed_paper_ids=tuple(reviewed_ids),
        episode_paper_ids=episode_ids,
        file_hashes=dict(sorted(file_hashes.items())),
        source_hashes=dict(sorted(source_hashes.items())),
        review_paths=dict(sorted(review_paths.items())),
        usage=usage,
    )


def write_artifact_index(path: Path, index: ArmArtifactIndex) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            json.dump(index.to_dict(), handle, indent=2, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            temporary_path = Path(handle.name)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _string_tuple(value: object, label: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{label} must be a string list")
    return tuple(value)


def _string_mapping(value: object, label: str) -> dict[str, str]:
    if not isinstance(value, dict) or not all(
        isinstance(key, str) and isinstance(item, str) for key, item in value.items()
    ):
        raise ValueError(f"{label} must map strings to strings")
    return dict(value)


def load_artifact_index(path: Path) -> ArmArtifactIndex:
    record = _read_json_object(path, "artifact index")
    required_fields = set(ArmArtifactIndex.__dataclass_fields__)
    if set(record) != required_fields:
        missing = sorted(required_fields - set(record))
        extra = sorted(set(record) - required_fields)
        raise ValueError(f"artifact index fields differ; missing={missing!r}, extra={extra!r}")
    arm_name = record["arm_name"]
    arm_root = record["arm_root"]
    valid = record["valid"]
    if not isinstance(arm_name, str) or not arm_name:
        raise ValueError("artifact index arm_name must be a nonempty string")
    if not isinstance(arm_root, str) or not Path(arm_root).is_absolute():
        raise ValueError("artifact index arm_root must be an absolute path string")
    if not isinstance(valid, bool):
        raise ValueError("artifact index valid must be a boolean")
    file_hashes = _string_mapping(record["file_hashes"], "artifact index file_hashes")
    review_paths = _string_mapping(record["review_paths"], "artifact index review_paths")
    source_hashes_value = record["source_hashes"]
    if not isinstance(source_hashes_value, dict):
        raise ValueError("artifact index source_hashes must be an object")
    source_hashes: dict[str, dict[str, str]] = {}
    for paper_id, hashes in source_hashes_value.items():
        if not isinstance(paper_id, str) or not paper_id:
            raise ValueError("artifact index source_hashes keys must be nonempty strings")
        source_hashes[paper_id] = _string_mapping(
            hashes, f"artifact index source_hashes.{paper_id}"
        )
    usage = record["usage"]
    if not isinstance(usage, dict):
        raise ValueError("artifact index usage must be an object")
    return ArmArtifactIndex(
        arm_name=arm_name,
        arm_root=arm_root,
        valid=valid,
        invalid_reasons=_string_tuple(record["invalid_reasons"], "artifact index invalid_reasons"),
        shortlist_paper_ids=_string_tuple(
            record["shortlist_paper_ids"], "artifact index shortlist_paper_ids"
        ),
        reviewed_paper_ids=_string_tuple(
            record["reviewed_paper_ids"], "artifact index reviewed_paper_ids"
        ),
        episode_paper_ids=_string_tuple(
            record["episode_paper_ids"], "artifact index episode_paper_ids"
        ),
        file_hashes=file_hashes,
        source_hashes=source_hashes,
        review_paths=review_paths,
        usage=dict(usage),
    )


def validate_artifact_index_files(index: ArmArtifactIndex) -> None:
    root = Path(index.arm_root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("artifact index arm_root must be an existing non-symlink directory")
    for relative_path, expected_hash in index.file_hashes.items():
        artifact = _safe_existing_file(root, relative_path, f"file_hashes.{relative_path}")
        if sha256_file(artifact) != expected_hash:
            raise ValueError(f"artifact hash changed after indexing: {relative_path}")
    for paper_id, relative_path in index.review_paths.items():
        review = _safe_existing_file(root, relative_path, f"review_paths.{paper_id}")
        recorded_hash = index.file_hashes.get(review.relative_to(root).as_posix())
        if recorded_hash is None:
            raise ValueError(f"review_paths.{paper_id} has no recorded file hash")
    for paper_id, source_hashes in index.source_hashes.items():
        for source_kind, expected_hash in source_hashes.items():
            suffix = "pdf" if source_kind == "pdf" else "txt" if source_kind == "fulltext" else None
            if suffix is None:
                raise ValueError(f"source_hashes.{paper_id} has unknown source kind {source_kind!r}")
            relative = Path("data/papers") / ("pdfs" if source_kind == "pdf" else "fulltext")
            relative /= f"{paper_id}.{suffix}"
            if index.file_hashes.get(relative.as_posix()) != expected_hash:
                raise ValueError(f"source_hashes.{paper_id}.{source_kind} differs from file_hashes")
