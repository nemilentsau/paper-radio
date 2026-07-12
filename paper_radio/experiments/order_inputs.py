import hashlib
import json
import random
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

EXPECTED_SOURCE_SHA256 = "4c1ae385862806a1142c612bf5627e63914de93ed42e8fd9a7bea608b5b51771"
EXPECTED_CANONICAL_SHA256 = "0f20edf1e868e6a239f3ed8f48226ca449a8f192adf8a36c21890a547e703182"
EXPECTED_CANDIDATE_COUNT = 201
SHUFFLE_SEED = 20260712
EXPECTED_PYTHON_VERSION = (3, 12, 12)
CONTEXT_PATHS = (
    Path("episodes"),
    Path("data/series/episode_angles.jsonl"),
    Path("data/memory"),
)


@dataclass(frozen=True)
class CandidateFingerprint:
    count: int
    source_sha256: str
    canonical_hash: str
    ordered_id_hash: str
    first_paper_ids: tuple[str, ...]


@dataclass(frozen=True)
class CandidateArmFingerprints:
    control: CandidateFingerprint
    treatment: CandidateFingerprint


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_candidate_records(path: Path) -> list[dict[str, object]]:
    loaded: Any = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list) or not loaded:
        raise ValueError("candidate source must be a nonempty JSON list")

    records: list[dict[str, object]] = []
    seen_ids: set[str] = set()
    for index, value in enumerate(loaded):
        if not isinstance(value, dict):
            raise ValueError(f"candidate at index {index} must be an object")
        raw_paper_id = value.get("paper_id")
        if isinstance(raw_paper_id, bool) or not isinstance(raw_paper_id, str) or not raw_paper_id.strip():
            raise ValueError(f"candidate at index {index} must have a nonempty string paper_id")
        paper_id = raw_paper_id.strip()
        if paper_id in seen_ids:
            raise ValueError(f"candidate source contains duplicate paper_id {paper_id!r}")
        seen_ids.add(paper_id)
        records.append(dict(value))
    return records


def candidate_fingerprint(path: Path) -> CandidateFingerprint:
    records = load_candidate_records(path)
    ordered_ids = [str(record["paper_id"]).strip() for record in records]
    canonical_records = sorted(records, key=lambda record: str(record["paper_id"]).strip())
    return CandidateFingerprint(
        count=len(records),
        source_sha256=sha256_file(path),
        canonical_hash=_sha256_bytes(_json_bytes(canonical_records)),
        ordered_id_hash=_sha256_bytes(_json_bytes(ordered_ids)),
        first_paper_ids=tuple(ordered_ids[:10]),
    )


def validate_frozen_source(path: Path) -> CandidateFingerprint:
    fingerprint = candidate_fingerprint(path)
    if fingerprint.count != EXPECTED_CANDIDATE_COUNT:
        raise ValueError(
            f"frozen candidate count mismatch: expected {EXPECTED_CANDIDATE_COUNT}, got {fingerprint.count}"
        )
    if fingerprint.source_sha256 != EXPECTED_SOURCE_SHA256:
        raise ValueError(
            "frozen candidate source SHA-256 mismatch: "
            f"expected {EXPECTED_SOURCE_SHA256}, got {fingerprint.source_sha256}"
        )
    if fingerprint.canonical_hash != EXPECTED_CANONICAL_SHA256:
        raise ValueError(
            "frozen candidate canonical hash mismatch: "
            f"expected {EXPECTED_CANONICAL_SHA256}, got {fingerprint.canonical_hash}"
        )
    return fingerprint


def _write_json_atomic(path: Path, value: object) -> None:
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
            json.dump(value, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            temporary_path = Path(handle.name)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def prepare_candidate_arms(
    source: Path,
    control_path: Path,
    treatment_path: Path,
    *,
    seed: int = SHUFFLE_SEED,
) -> CandidateArmFingerprints:
    records = load_candidate_records(source)
    source_fingerprint = candidate_fingerprint(source)
    treatment_records = [dict(record) for record in records]
    random.Random(seed).shuffle(treatment_records)

    control_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, control_path)
    _write_json_atomic(treatment_path, treatment_records)

    control_fingerprint = candidate_fingerprint(control_path)
    treatment_fingerprint = candidate_fingerprint(treatment_path)
    if control_fingerprint.source_sha256 != source_fingerprint.source_sha256:
        raise ValueError("control candidate copy is not byte-exact")
    if treatment_fingerprint.canonical_hash != control_fingerprint.canonical_hash:
        raise ValueError("treatment candidate membership or content changed during shuffle")
    if len(records) > 1 and treatment_fingerprint.ordered_id_hash == control_fingerprint.ordered_id_hash:
        raise ValueError("treatment candidate order did not change")
    return CandidateArmFingerprints(control=control_fingerprint, treatment=treatment_fingerprint)


def _context_entries(root: Path, path: Path) -> list[tuple[str, str, str]]:
    absolute = root / path
    if not absolute.exists() and not absolute.is_symlink():
        raise ValueError(f"context path is missing: {path.as_posix()}")
    if absolute.is_symlink():
        raise ValueError(f"context path must not be a symlink: {path.as_posix()}")
    if absolute.is_file():
        return [("file", path.as_posix(), sha256_file(absolute))]
    if not absolute.is_dir():
        raise ValueError(f"context path is not a file or directory: {path.as_posix()}")

    entries: list[tuple[str, str, str]] = [("directory", path.as_posix(), "")]
    for child in sorted(absolute.rglob("*"), key=lambda candidate: candidate.relative_to(root).as_posix()):
        relative = child.relative_to(root).as_posix()
        if child.is_symlink():
            raise ValueError(f"context path must not contain symlinks: {relative}")
        if child.is_dir():
            entries.append(("directory", relative, ""))
        elif child.is_file():
            entries.append(("file", relative, sha256_file(child)))
        else:
            raise ValueError(f"context path contains unsupported filesystem entry: {relative}")
    return entries


def hash_context_tree(root: Path, paths: tuple[Path, ...] = CONTEXT_PATHS) -> str:
    entries: list[tuple[str, str, str]] = []
    for path in paths:
        entries.extend(_context_entries(root, path))
    return _sha256_bytes(_json_bytes(entries))
