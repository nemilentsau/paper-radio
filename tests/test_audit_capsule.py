import fcntl
import hashlib
import json
import multiprocessing
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import paper_radio.episodes.audit_capsule as audit_module
from paper_radio.agents.contracts import job_contract
from paper_radio.episodes.audit_capsule import (
    AuditCapsuleError,
    EpisodePublicationTransaction,
    audit_capsule_paths,
    confirm_episode_replacement,
    finalize_audit_capsule,
    prepare_episode_replacement,
    preview_episode_replacement,
    publish_replacement_episode,
    publish_staged_episode,
    stage_audit_capsule_evidence,
    validate_audit_capsule,
)
from paper_radio.records.papers import PaperRecord, write_paper_record


def _canonical_sha256(value: object) -> str:
    serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _sha256(contents: bytes) -> str:
    return hashlib.sha256(contents).hexdigest()


def _tree_bytes(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _hold_publication_lock(root: str, ready: Any, release: Any) -> None:
    with audit_module._publication_lock(Path(root)):
        ready.set()
        if not release.wait(10):
            raise RuntimeError("timed out waiting to release publication lock")


def _probe_then_enter_publication_lock(
    root: str,
    exclusion_observed: Any,
    release: Any,
    entered: Any,
) -> None:
    lock_path = Path(root) / ".paper-radio/publication.lock"
    descriptor = os.open(lock_path, os.O_RDWR | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            exclusion_observed.set()
        else:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            raise AssertionError("second process acquired publication lock before release")
    finally:
        os.close(descriptor)
    if not release.wait(10):
        raise RuntimeError("timed out waiting for holder release")
    with audit_module._publication_lock(Path(root)):
        entered.set()


class AuditCapsuleFixture:
    def __init__(self, root: Path, reviewed_ids: list[str] | None = None, *, selected_count: int = 1) -> None:
        self.root = root
        schedule = root / "config" / "arxiv_announcement_schedule.yaml"
        schedule.parent.mkdir(parents=True, exist_ok=True)
        schedule.write_text(
            'timezone: "America/New_York"\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: {}\n',
            encoding="utf-8",
        )
        self.episode = root / "episodes" / "2026-07-10" / "01_frontier_ml_roundup"
        self.episode.mkdir(parents=True, exist_ok=True)
        self.reviewed_ids = reviewed_ids or ["arxiv-2607.00001", "arxiv-2607.00002"]
        self.selected_count = selected_count
        self.review_paths = [f"data/reviews/{paper_id}.json" for paper_id in self.reviewed_ids]
        for index, paper_id in enumerate(self.reviewed_ids, start=1):
            self.write_paper_and_review(paper_id, index)
        self.universe_path = root / "data" / "candidates" / "2026-07-10" / "frontier.universe.json"
        self.write_universe()
        self.selection_path = self.episode / "episode_selection.json"
        self.write_selection()

    def write_paper_and_review(self, paper_id: str, index: int) -> None:
        source_id = paper_id.removeprefix("arxiv-")
        pdf_path = self.root / "data" / "papers" / "pdfs" / f"{paper_id}.pdf"
        full_text_path = self.root / "data" / "papers" / "fulltext" / f"{paper_id}.md"
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        full_text_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(f"pdf-{paper_id}".encode())
        full_text_path.write_text(f"full text {paper_id}\n", encoding="utf-8")
        write_paper_record(
            self.root,
            PaperRecord(
                paper_id=paper_id,
                source="arxiv",
                source_id=source_id,
                title=f"Paper {index}",
                authors=("Ada Lovelace", "Grace Hopper"),
                abstract="This abstract must never enter the compact durable snapshot.",
                published_at=f"2026-07-0{index}T12:00:00Z",
                updated_at=f"2026-07-0{index + 1}T12:00:00Z",
                categories=("cs.LG", "cs.AI"),
                pdf_url=f"https://arxiv.org/pdf/{source_id}",
                abs_url=f"https://arxiv.org/abs/{source_id}",
                source_types=("frontier",),
                status="shortlisted",
                local_pdf_path=pdf_path.relative_to(self.root).as_posix(),
                full_text_path=full_text_path.relative_to(self.root).as_posix(),
                author_affiliations=("Enrichment Institute",),
                trusted_orgs=("Enrichment Institute",),
                hf_daily_upvotes=99,
            ),
        )
        review_path = self.root / "data" / "reviews" / f"{paper_id}.json"
        review_path.parent.mkdir(parents=True, exist_ok=True)
        review_path.write_text(
            json.dumps(
                {
                    "paper_id": paper_id,
                    "one_line_claim": "The paper makes a concrete and testable scientific claim.",
                    "what_they_tested": "The authors compare the method against several relevant baselines.",
                    "strongest_point": "The central ablation directly addresses the proposed mechanism.",
                    "weakest_point": "The evaluation remains narrow relative to the broad headline claim.",
                    "missing_baselines": ["A matched compute baseline is missing from the main table."],
                    "missing_ablations": ["Seed variance is not reported for the principal experiment."],
                    "red_flags": ["The paper generalizes beyond the settings that were evaluated."],
                    "positive_signals": ["The released evaluation protocol is concrete and reproducible."],
                    "research_score": 7.0,
                    "podcast_score": 8.0,
                    "overclaim_score": 5.0,
                    "replication_interest": 7.0,
                    "verdict": "A useful paper to discuss with explicit caveats about generalization.",
                    "citations": ["The main comparison appears in Table 2 of the local paper source."],
                },
                indent=2,
            )
            + "\n\n",
            encoding="utf-8",
        )

    def universe(self) -> dict[str, object]:
        papers = [
            {
                "paper_id": paper_id,
                "query_memberships": ["machine_learning", "artificial_intelligence"],
                "exclusion_reason": None,
            }
            for paper_id in sorted(self.reviewed_ids)
        ]
        return {
            "schema_version": 1,
            "listing_date": "2026-07-10",
            "submitted_at_start": "2026-07-08T18:00:00Z",
            "submitted_at_end": "2026-07-09T17:59:59Z",
            "schedule_kind": "normal",
            "timezone": "America/New_York",
            "preset": {
                "name": "frontier",
                "source": "arxiv_recent",
                "config_sha256": "a" * 64,
            },
            "queries": [
                {"name": "machine_learning", "query_text_sha256": "b" * 64, "raw_count": 2},
                {
                    "name": "artificial_intelligence",
                    "query_text_sha256": "c" * 64,
                    "raw_count": 2,
                },
            ],
            "deduplicated_count": len(papers),
            "eligible_count": len(papers),
            "papers": papers,
            "candidate_id_rows_sha256": _canonical_sha256(papers),
        }

    def write_universe(self, value: object | None = None) -> None:
        self.universe_path.parent.mkdir(parents=True, exist_ok=True)
        self.universe_path.write_text(
            json.dumps(self.universe() if value is None else value, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def selection(self) -> dict[str, object]:
        return {
            "episode_id": "episode-2026-07-10-01-frontier-ml-roundup",
            "title": "Frontier ML roundup for July 10",
            "episode_type": "frontier_ml_roundup",
            "review_paths": list(self.review_paths),
            "max_selected": self.selected_count,
            "selection_rationale": (
                "The selected paper gives the strongest evidence-backed episode anchor, while the rejected "
                "paper repeats a less distinctive empirical comparison and contributes less editorial contrast."
            ),
            "selected_papers": [
                {
                    "paper_id": paper_id,
                    "episode_role": "anchor",
                    "selection_rationale": "It supplies the most concrete comparison and useful critique.",
                    "research_score": 7.0,
                    "podcast_score": 8.0,
                }
                for paper_id in self.reviewed_ids[: self.selected_count]
            ],
            "rejected_papers": [
                {
                    "paper_id": paper_id,
                    "rejection_rationale": "The evidence is less distinctive than the selected anchor paper.",
                }
                for paper_id in self.reviewed_ids[self.selected_count :]
            ],
            "citations": list(self.review_paths),
            "missing_inputs": [],
        }

    def write_selection(self, value: object | None = None) -> None:
        self.selection_path.write_text(
            json.dumps(self.selection() if value is None else value, indent=2) + "\n",
            encoding="utf-8",
        )

    def stage(self):
        return stage_audit_capsule_evidence(
            self.root,
            self.episode.relative_to(self.root),
            self.universe_path,
            self.reviewed_ids,
            self.selection_path,
        )

    def write_downstream(self, *, dossier_only: bool = False) -> None:
        selected_ids = [str(row["paper_id"]) for row in self.selection()["selected_papers"]]  # type: ignore[index]
        manifest = {
            "episode_id": "episode-2026-07-10-01-frontier-ml-roundup",
            "title": "Frontier ML roundup for July 10",
            "episode_type": "frontier_ml_roundup",
            "paper_ids": selected_ids,
            "script_job_id": "episode-2026-07-10-01-frontier-ml-roundup-dossier",
        }
        artifacts: dict[str, object | str] = {
            "manifest.json": manifest,
            "episode_angle.json": {
                "episode_id": manifest["episode_id"],
                "supporting_papers": selected_ids,
            },
            "memory_note.md": "# Memory Note\n",
            "notebooklm_bundle/research_dossier.md": "# Research Dossier\n",
            "notebooklm_bundle/HANDOFF.md": "# NotebookLM Handoff\n",
        }
        if not dossier_only:
            artifacts.update(
                {
                    "research_ideas.json": {
                        "episode_id": manifest["episode_id"],
                        "ideas": [{"seed_papers": selected_ids}],
                    },
                    "research_ideas.md": "# Research Ideas\n",
                }
            )
        for relative, contents in artifacts.items():
            path = self.episode / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(contents, str):
                path.write_text(contents, encoding="utf-8")
            else:
                path.write_text(json.dumps(contents, indent=2) + "\n", encoding="utf-8")

    def usage(self, *, dossier_only: bool = False) -> tuple[dict[str, object], Path]:
        episode_id = "episode-2026-07-10-01-frontier-ml-roundup"
        transient_outputs = ["script.json", "memory_card_selection.json"]
        if not dossier_only:
            transient_outputs.append("memory_update.json")
        for relative in transient_outputs:
            (self.episode / relative).write_text("{}\n", encoding="utf-8")
        if not dossier_only:
            episode_relative = self.episode.relative_to(self.root).as_posix()
            (self.episode / "memory_update.json").write_text(
                json.dumps(
                    {
                        "episode_id": episode_id,
                        "updates": [],
                        "proposed_new_tags": [],
                        "no_update_reason": (
                            "The fixture does not propose durable memory because it only exercises capsule plumbing."
                        ),
                        "citations": [
                            f"{episode_relative}/memory_note.md",
                            f"{episode_relative}/notebooklm_bundle/research_dossier.md",
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
        job_rows: list[dict[str, object]] = [
            *[
                self._usage_row(f"review-{paper_id}", "review", f"data/reviews/{paper_id}.json")
                for paper_id in self.reviewed_ids
            ],
            self._usage_row(f"{episode_id}-selection", "episode_selection", str(self.selection_path)),
            self._usage_row(
                f"{episode_id}-memory-card-selection",
                "memory_card_selection",
                str(self.episode / "memory_card_selection.json"),
                status="reused",
            ),
            self._usage_row(f"{episode_id}-dossier", "source_dossier", str(self.episode / "script.json")),
        ]
        if not dossier_only:
            job_rows.extend(
                [
                    self._usage_row(
                        f"{episode_id}-research-ideas",
                        "research_ideas",
                        str(self.episode / "research_ideas.json"),
                    ),
                    self._usage_row(
                        f"{episode_id}-promote-memory",
                        "promote_memory",
                        str(self.episode / "memory_update.json"),
                    ),
                ]
            )
        manifests: dict[Path, list[dict[str, object]]] = {}
        episode_manifest = json.loads((self.episode / "manifest.json").read_text(encoding="utf-8"))
        selected_ids = list(episode_manifest["paper_ids"])
        episode_relative = self.episode.relative_to(self.root).as_posix()
        selected_review_paths = [
            f"{episode_relative}/audit/reviews/{paper_id}.json"
            for paper_id in selected_ids
        ]
        for record in job_rows:
            manifest_path = self.root / str(record["manifest_path"])
            output_path = Path(str(record["output_path"]))
            if output_path.is_absolute():
                output_path = output_path.relative_to(self.root)
            job = {
                "job_id": record["job_id"],
                "kind": record["kind"],
                "input_paths": [self.episode.relative_to(self.root).joinpath("manifest.json").as_posix()],
                "output_path": output_path.as_posix(),
            }
            kind = record["kind"]
            if kind == "review":
                job["paper_id"] = str(record["job_id"]).removeprefix("review-")
            elif kind == "episode_selection":
                job.update(
                    {
                        "episode_id": episode_id,
                        "paper_ids": list(self.reviewed_ids),
                        "review_paths": list(self.review_paths),
                        "input_paths": list(self.review_paths),
                    }
                )
            else:
                job.update({"episode_id": episode_id, "paper_ids": selected_ids})
                if kind in {"memory_card_selection", "source_dossier", "research_ideas"}:
                    job["review_paths"] = selected_review_paths
            if record["kind"] == "source_dossier":
                episode_relative = self.episode.relative_to(self.root)
                job.update(
                    {
                        "bundle_output_path": episode_relative.joinpath(
                            "notebooklm_bundle/research_dossier.md"
                        ).as_posix(),
                        "memory_note_path": episode_relative.joinpath("memory_note.md").as_posix(),
                    }
                )
            if record["kind"] == "research_ideas":
                job["research_ideas_markdown_path"] = (
                    self.episode.relative_to(self.root).joinpath("research_ideas.md").as_posix()
                )
            manifests.setdefault(manifest_path, []).append(job)
        for manifest_path, rows in manifests.items():
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        usage_path = self.root / "logs" / "agent-runs" / "fixed-run" / "usage.jsonl"
        usage_path.parent.mkdir(parents=True)
        usage_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in job_rows), encoding="utf-8")
        totals = {"input_tokens": 10 * (len(job_rows) - 1), "output_tokens": 2 * (len(job_rows) - 1)}
        summary: dict[str, object] = {
            "run_id": "fixed-run",
            "usage_log_path": usage_path.relative_to(self.root).as_posix(),
            "call_count": len(job_rows),
            "executed_call_count": len(job_rows) - 1,
            "reused_call_count": 1,
            "failed_call_count": 0,
            "token_usage_totals": totals,
            "elapsed_seconds_total": float(len(job_rows) - 1),
        }
        self._initialize_git_repository()
        return summary, usage_path

    def _initialize_git_repository(self) -> None:
        (self.root / ".gitignore").write_text(
            "episodes/**/audit/reviewed_papers.json\nepisodes/**/audit/run_receipt.json\n",
            encoding="utf-8",
        )
        commands = (
            ["git", "init"],
            ["git", "config", "user.email", "audit@example.test"],
            ["git", "config", "user.name", "Audit Fixture"],
            ["git", "add", "."],
            ["git", "commit", "-m", "fixture"],
        )
        for command in commands:
            subprocess.run(command, cwd=self.root, check=True, capture_output=True, text=True)

    @staticmethod
    def _usage_row(job_id: str, kind: str, output_path: str, status: str = "executed") -> dict[str, object]:
        return {
            "run_id": "fixed-run",
            "timestamp": "2026-07-12T22:00:00+00:00",
            "job_id": job_id,
            "kind": kind,
            "stage": kind,
            "agent": "codex",
            "model": "gpt-5.6-sol",
            "manifest_path": job_contract(kind).manifest_relpath,
            "output_path": output_path,
            "status": status,
            "elapsed_seconds": 0.0 if status == "reused" else 1.0,
            "usage_status": "reused" if status == "reused" else "captured",
            "usage": {} if status == "reused" else {"input_tokens": 10, "output_tokens": 2},
        }


class AuditCapsuleTest(unittest.TestCase):
    def _finalized_transaction_fixture(
        self,
        project_root: Path,
        run_id: str,
        *,
        reviewed_ids: list[str] | None = None,
        dossier_text: str | None = None,
    ) -> tuple[EpisodePublicationTransaction, AuditCapsuleFixture]:
        schedule = project_root / "config/arxiv_announcement_schedule.yaml"
        schedule.parent.mkdir(parents=True, exist_ok=True)
        if not schedule.exists():
            schedule.write_text(
                'timezone: "America/New_York"\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: {}\n',
                encoding="utf-8",
            )
        transaction = EpisodePublicationTransaction(project_root, run_id, seed_paths=["config"])
        fixture = AuditCapsuleFixture(transaction.staging_root, reviewed_ids=reviewed_ids)
        fixture.stage()
        fixture.write_downstream()
        if dossier_text is not None:
            (fixture.episode / "notebooklm_bundle/research_dossier.md").write_text(
                dossier_text,
                encoding="utf-8",
            )
        summary, usage_path = fixture.usage()
        finalize_audit_capsule(
            fixture.root,
            fixture.episode.relative_to(fixture.root),
            summary,
            usage_path,
            "codex",
        )
        return transaction, fixture

    def test_publication_transaction_preserves_logical_layout_and_only_seeds_tracked_default_inputs(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config/discovery_presets.yaml").write_text("presets: {}\n", encoding="utf-8")
            (root / "config/local-overrides.yaml").write_text("local: true\n", encoding="utf-8")
            (root / "data/memory").mkdir(parents=True)
            (root / "data/memory/vocab.json").write_text("{}\n", encoding="utf-8")
            (root / "data/memory/private-notes.md").write_text("local notes\n", encoding="utf-8")
            (root / "data/series").mkdir(parents=True)
            (root / "data/series/episode_angles.jsonl").write_text(
                '{"episode_id":"prior-episode"}\n',
                encoding="utf-8",
            )
            (root / "data/reviews").mkdir(parents=True)
            (root / "data/reviews/runtime.json").write_text("runtime\n", encoding="utf-8")
            commands = (
                ["git", "init"],
                ["git", "config", "user.email", "audit@example.test"],
                ["git", "config", "user.name", "Audit Fixture"],
                [
                    "git",
                    "add",
                    "config/discovery_presets.yaml",
                    "data/memory/vocab.json",
                    "data/series/episode_angles.jsonl",
                ],
                ["git", "commit", "-m", "tracked defaults"],
            )
            for command in commands:
                subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)

            transaction = EpisodePublicationTransaction(root, "run-2026-07-13_001")
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")

            self.assertEqual(
                transaction.staging_root,
                root / ".paper-radio/staging/run-2026-07-13_001",
            )
            self.assertEqual(
                transaction.staged_episode(logical_episode),
                transaction.staging_root / logical_episode,
            )
            self.assertEqual(
                (transaction.staging_root / "config/discovery_presets.yaml").read_bytes(),
                (root / "config/discovery_presets.yaml").read_bytes(),
            )
            self.assertEqual(
                (transaction.staging_root / "data/memory/vocab.json").read_bytes(),
                (root / "data/memory/vocab.json").read_bytes(),
            )
            self.assertEqual(
                (transaction.staging_root / "data/series/episode_angles.jsonl").read_bytes(),
                (root / "data/series/episode_angles.jsonl").read_bytes(),
            )
            self.assertFalse((transaction.staging_root / "config/local-overrides.yaml").exists())
            self.assertFalse((transaction.staging_root / "data/memory/private-notes.md").exists())
            self.assertFalse((transaction.staging_root / "data/reviews/runtime.json").exists())

            copied = transaction.copy_inputs(["data/reviews/runtime.json"])
            self.assertEqual(copied, [transaction.staging_root / "data/reviews/runtime.json"])
            self.assertEqual(copied[0].read_text(encoding="utf-8"), "runtime\n")

    def test_default_seed_copy_rejects_deleted_tracked_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tracked = root / "config/tracked.yaml"
            tracked.parent.mkdir(parents=True)
            tracked.write_text("tracked: true\n", encoding="utf-8")
            commands = (
                ["git", "init"],
                ["git", "config", "user.email", "audit@example.test"],
                ["git", "config", "user.name", "Audit Fixture"],
                ["git", "add", "config/tracked.yaml"],
                ["git", "commit", "-m", "tracked default"],
            )
            for command in commands:
                subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)
            tracked.unlink()

            with self.assertRaisesRegex(AuditCapsuleError, "tracked default input.*missing"):
                EpisodePublicationTransaction(root, "deleted-tracked-input")

    def test_default_seed_copy_rejects_dangling_tracked_symlink_as_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tracked = root / "data/memory/dangling.md"
            tracked.parent.mkdir(parents=True)
            tracked.symlink_to(root / "missing-target.md")
            commands = (
                ["git", "init"],
                ["git", "config", "user.email", "audit@example.test"],
                ["git", "config", "user.name", "Audit Fixture"],
                ["git", "add", "data/memory/dangling.md"],
                ["git", "commit", "-m", "tracked dangling symlink"],
            )
            for command in commands:
                subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)

            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                EpisodePublicationTransaction(root, "dangling-tracked-symlink")

    def test_publication_transaction_rejects_unsafe_run_ids_paths_and_symlinks(self) -> None:
        unsafe_run_ids = ("", ".", "..", "nested/run", "nested\\run")
        for run_id in unsafe_run_ids:
            with self.subTest(run_id=run_id), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises((AuditCapsuleError, ValueError)):
                    EpisodePublicationTransaction(Path(tmp), run_id)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            (root / "data").mkdir()
            (root / "data/input.json").write_text("{}\n", encoding="utf-8")
            transaction = EpisodePublicationTransaction(root, "safe-run", seed_paths=[])
            for raw_path in (Path("../outside"), (root / "data/input.json").resolve()):
                with self.subTest(raw_path=raw_path), self.assertRaisesRegex(
                    AuditCapsuleError, r"project-relative|\.\."
                ):
                    transaction.copy_inputs([raw_path])
            with self.assertRaisesRegex(AuditCapsuleError, "episodes/<listing-date>/<slug>"):
                transaction.staged_episode("data/not-an-episode")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            (root / ".paper-radio").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                EpisodePublicationTransaction(root, "redirected")

    def test_missing_final_publishes_exact_valid_tree_and_identical_retry_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transaction, fixture = self._finalized_transaction_fixture(root, "publish-once")
            staged_episode = fixture.episode
            expected = _tree_bytes(staged_episode)
            logical_episode = staged_episode.relative_to(transaction.staging_root)

            published = publish_staged_episode(root, staged_episode, logical_episode)

            self.assertEqual(published, root / logical_episode)
            self.assertEqual(_tree_bytes(published), expected)
            self.assertFalse(transaction.staging_root.exists())
            with self.assertRaisesRegex(FileExistsError, "explicit replacement|already published"):
                publish_staged_episode(root, staged_episode, logical_episode)
            self.assertEqual(_tree_bytes(published), expected)

    def test_existing_final_and_invalid_staging_are_refused_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transaction = EpisodePublicationTransaction(root, "refuse-existing", seed_paths=[])
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")
            staged_episode = transaction.staged_episode(logical_episode)
            staged_episode.mkdir(parents=True)
            (staged_episode / "partial.txt").write_text("partial\n", encoding="utf-8")
            final_episode = root / logical_episode
            final_episode.mkdir(parents=True)
            (final_episode / "sentinel").write_bytes(b"original\x00bytes")
            before = _tree_bytes(final_episode)

            with self.assertRaisesRegex(FileExistsError, "explicit replacement"):
                publish_staged_episode(root, staged_episode, logical_episode)

            self.assertEqual(_tree_bytes(final_episode), before)
            self.assertTrue(staged_episode.exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transaction = EpisodePublicationTransaction(root, "invalid-stage", seed_paths=[])
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")
            staged_episode = transaction.staged_episode(logical_episode)
            staged_episode.mkdir(parents=True)
            (staged_episode / "manifest.json").write_text("{}\n", encoding="utf-8")

            with self.assertRaisesRegex(AuditCapsuleError, "capsule|validation|invalid"):
                publish_staged_episode(root, staged_episode, logical_episode)

            self.assertFalse((root / logical_episode).exists())
            self.assertTrue(transaction.staging_root.exists())

    def test_publication_rejects_symlinked_staging_and_final_nodes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            transaction = EpisodePublicationTransaction(root, "symlink-stage", seed_paths=[])
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")
            staged_episode = transaction.staged_episode(logical_episode)
            staged_episode.parent.mkdir(parents=True)
            staged_episode.symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                publish_staged_episode(root, staged_episode, logical_episode)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            transaction, fixture = self._finalized_transaction_fixture(root, "symlink-final")
            (root / "episodes").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                publish_staged_episode(
                    root,
                    fixture.episode,
                    fixture.episode.relative_to(transaction.staging_root),
                )

    def test_replace_failure_leaves_final_absent_and_staging_for_inspection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transaction, fixture = self._finalized_transaction_fixture(root, "replace-fails")
            logical_episode = fixture.episode.relative_to(transaction.staging_root)

            with (
                patch.object(
                    audit_module,
                    "_rename_directory_no_replace",
                    side_effect=OSError("injected"),
                    create=True,
                ),
                self.assertRaisesRegex(RuntimeError, str(fixture.episode)),
            ):
                publish_staged_episode(root, fixture.episode, logical_episode)

            self.assertFalse((root / logical_episode).exists())
            self.assertTrue(transaction.staging_root.exists())
            self.assertTrue(fixture.episode.exists())

    def test_concurrent_final_created_at_rename_boundary_wins_without_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transaction, fixture = self._finalized_transaction_fixture(root, "publish-race")
            logical_episode = fixture.episode.relative_to(transaction.staging_root)
            final_episode = root / logical_episode
            real_no_replace = getattr(audit_module, "_rename_directory_no_replace", None)
            real_replace = os.replace
            competing_inode: int | None = None

            def create_competing_final(destination: Path | str) -> None:
                nonlocal competing_inode
                target = Path(destination)
                target.mkdir()
                competing_inode = target.stat().st_ino

            def race_at_no_replace(*arguments: object, **keywords: object) -> None:
                create_competing_final(final_episode)
                if real_no_replace is None:
                    raise AssertionError("atomic no-replace primitive is unavailable")
                cast(Any, real_no_replace)(*arguments, **keywords)

            def race_at_unsafe_replace(source: Path | str, destination: Path | str) -> None:
                create_competing_final(destination)
                real_replace(source, destination)

            with (
                patch.object(
                    audit_module,
                    "_rename_directory_no_replace",
                    side_effect=race_at_no_replace,
                    create=True,
                ),
                patch("paper_radio.episodes.audit_capsule.os.replace", side_effect=race_at_unsafe_replace),
                self.assertRaisesRegex(FileExistsError, "explicit replacement"),
            ):
                publish_staged_episode(root, fixture.episode, logical_episode)

            self.assertEqual(final_episode.stat().st_ino, competing_inode)
            self.assertEqual(_tree_bytes(final_episode), {})
            self.assertTrue(fixture.episode.exists())
            self.assertTrue(transaction.staging_root.exists())

    def test_destination_parent_symlink_swap_at_rename_boundary_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            transaction, fixture = self._finalized_transaction_fixture(root, "parent-swap")
            logical_episode = fixture.episode.relative_to(transaction.staging_root)
            final_episode = root / logical_episode
            destination_parent = final_episode.parent
            displaced_parent = destination_parent.with_name(f"{destination_parent.name}-displaced")
            real_no_replace = audit_module._rename_directory_no_replace

            def swap_parent_then_rename(
                project_root: Path,
                source: Path,
                destination: Path,
                **keywords: object,
            ) -> None:
                destination_parent.rename(displaced_parent)
                destination_parent.symlink_to(outside, target_is_directory=True)
                cast(Any, real_no_replace)(project_root, source, destination, **keywords)

            with (
                patch.object(audit_module, "_rename_directory_no_replace", side_effect=swap_parent_then_rename),
                self.assertRaisesRegex(AuditCapsuleError, "symlink|anchored|directory"),
            ):
                publish_staged_episode(root, fixture.episode, logical_episode)

            self.assertFalse((outside / final_episode.name).exists())
            self.assertTrue(fixture.episode.exists())
            self.assertTrue(transaction.staging_root.exists())

    def test_validated_staged_episode_substitution_at_native_boundary_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transaction, fixture = self._finalized_transaction_fixture(root, "source-substitution")
            logical_episode = fixture.episode.relative_to(transaction.staging_root)
            final_episode = root / logical_episode
            retained_valid_episode = fixture.episode.with_name(f"{fixture.episode.name}-validated")
            validated_bytes = _tree_bytes(fixture.episode)
            real_native_rename = audit_module._native_anchored_rename

            def substitute_source_then_rename(*arguments: object, **keywords: object) -> None:
                fixture.episode.rename(retained_valid_episode)
                fixture.episode.mkdir()
                (fixture.episode / "unvalidated.txt").write_text("not the validated episode\n", encoding="utf-8")
                cast(Any, real_native_rename)(*arguments, **keywords)

            with (
                patch.object(
                    audit_module,
                    "_native_anchored_rename",
                    side_effect=substitute_source_then_rename,
                ),
                self.assertRaisesRegex(AuditCapsuleError, "source.*identity|validated.*source.*changed"),
            ):
                publish_staged_episode(root, fixture.episode, logical_episode)

            self.assertFalse(final_episode.exists())
            self.assertEqual(_tree_bytes(retained_valid_episode), validated_bytes)
            self.assertEqual(
                _tree_bytes(fixture.episode),
                {"unvalidated.txt": b"not the validated episode\n"},
            )
            self.assertTrue(transaction.staging_root.exists())

    def test_opened_destination_parent_displacement_before_native_call_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            transaction, fixture = self._finalized_transaction_fixture(root, "parent-displacement")
            logical_episode = fixture.episode.relative_to(transaction.staging_root)
            final_episode = root / logical_episode
            destination_parent = final_episode.parent
            displaced_parent = outside / destination_parent.name
            real_native_rename = audit_module._native_anchored_rename

            def displace_opened_parent_then_rename(*arguments: object, **keywords: object) -> None:
                destination_parent.rename(displaced_parent)
                destination_parent.symlink_to(displaced_parent, target_is_directory=True)
                cast(Any, real_native_rename)(*arguments, **keywords)

            with (
                patch.object(
                    audit_module,
                    "_native_anchored_rename",
                    side_effect=displace_opened_parent_then_rename,
                ),
                self.assertRaisesRegex(AuditCapsuleError, "destination parent.*reachable|symlink|identity"),
            ):
                publish_staged_episode(root, fixture.episode, logical_episode)

            self.assertFalse((displaced_parent / final_episode.name).exists())
            self.assertTrue(fixture.episode.exists())
            self.assertTrue(transaction.staging_root.exists())

    def test_committed_new_publication_returns_success_when_cleanup_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transaction, fixture = self._finalized_transaction_fixture(root, "cleanup-fails")
            logical_episode = fixture.episode.relative_to(transaction.staging_root)
            final_episode = root / logical_episode
            new_bytes = _tree_bytes(fixture.episode)

            try:
                with (
                    patch.object(
                        audit_module,
                        "_remove_successful_transaction",
                        side_effect=OSError("injected cleanup failure"),
                    ),
                    self.assertWarnsRegex(RuntimeWarning, "publication committed.*cleanup.*staging"),
                ):
                    published = publish_staged_episode(root, fixture.episode, logical_episode)
            except OSError as error:
                self.fail(f"cleanup failure escaped after committed publication: {error}")

            self.assertEqual(published, final_episode)
            self.assertEqual(_tree_bytes(final_episode), new_bytes)
            self.assertTrue(transaction.staging_root.exists())

    def test_publication_lock_serializes_two_processes_until_explicit_release(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            EpisodePublicationTransaction(root, "lock-serialization", seed_paths=[])
            context = multiprocessing.get_context("spawn")
            ready = context.Event()
            release = context.Event()
            exclusion_observed = context.Event()
            entered = context.Event()
            holder = context.Process(
                target=_hold_publication_lock,
                args=(str(root), ready, release),
            )
            contender = context.Process(
                target=_probe_then_enter_publication_lock,
                args=(str(root), exclusion_observed, release, entered),
            )
            try:
                holder.start()
                self.assertTrue(ready.wait(10), "holder did not acquire publication lock")
                contender.start()
                self.assertTrue(
                    exclusion_observed.wait(10),
                    "second process did not observe lock exclusion",
                )
                self.assertFalse(entered.is_set())
                release.set()
                self.assertTrue(entered.wait(10), "second process did not enter after release")
            finally:
                release.set()
                for process in (contender, holder):
                    if process.pid is None:
                        continue
                    process.join(10)
                    if process.is_alive():
                        process.terminate()
                        process.join(10)
            self.assertEqual(holder.exitcode, 0)
            self.assertEqual(contender.exitcode, 0)

    def test_unsafe_sibling_in_staging_transaction_is_rejected_before_publication(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            transaction, fixture = self._finalized_transaction_fixture(root, "unsafe-sibling")
            logical_episode = fixture.episode.relative_to(transaction.staging_root)
            (transaction.staging_root / "unsafe-sibling").symlink_to(outside, target_is_directory=True)

            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                publish_staged_episode(root, fixture.episode, logical_episode)

            self.assertFalse((root / logical_episode).exists())
            self.assertTrue(fixture.episode.exists())
            self.assertTrue(transaction.staging_root.exists())

    def test_replacement_preview_is_deterministic_and_approval_is_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
            old_bytes = _tree_bytes(final_episode)
            new_ids = ["arxiv-2607.00001", "arxiv-2607.00003"]
            new_transaction, new_fixture = self._finalized_transaction_fixture(
                root,
                "new",
                reviewed_ids=new_ids,
                dossier_text="# Changed Research Dossier\n",
            )
            diff_path = Path(".paper-radio/replacement-diffs/frontier.json")

            first = prepare_episode_replacement(
                root,
                new_fixture.episode,
                logical_episode,
                diff_path=diff_path,
            )
            second = publish_replacement_episode(
                root,
                new_fixture.episode,
                logical_episode,
                approved=False,
                diff_path=diff_path,
            )

            self.assertEqual(first, second)
            self.assertEqual(
                (root / diff_path).read_bytes(),
                (json.dumps(first, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode(),
            )
            self.assertEqual(_tree_bytes(final_episode), old_bytes)
            self.assertEqual(first["candidate_universe"]["before_count"], 2)  # type: ignore[index]
            self.assertEqual(first["candidate_universe"]["after_count"], 2)  # type: ignore[index]
            self.assertEqual(first["candidate_universe"]["added_ids"], ["arxiv-2607.00003"])  # type: ignore[index]
            self.assertEqual(first["reviewed_papers"]["removed_ids"], ["arxiv-2607.00002"])  # type: ignore[index]
            self.assertTrue(first["dossier"]["content_changed"])  # type: ignore[index]
            self.assertIn("scores", first["selection"])  # type: ignore[operator]
            self.assertTrue(new_transaction.staging_root.exists())

    def test_tokenized_replacement_preview_reports_bound_trees_and_reviewable_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old-token-preview")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
            old_bytes = _tree_bytes(final_episode)
            _new_transaction, new_fixture = self._finalized_transaction_fixture(
                root,
                "new-token-preview",
                reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
                dossier_text="# Token-bound replacement dossier\n",
            )
            staged_bytes = _tree_bytes(new_fixture.episode)

            preview = preview_episode_replacement(root, new_fixture.episode, logical_episode)

            self.assertEqual(preview["episode_path"], logical_episode.as_posix())
            self.assertEqual(preview["staged_episode_path"], new_fixture.episode.relative_to(root).as_posix())
            self.assertRegex(str(preview["existing_tree_sha256"]), r"^[0-9a-f]{64}$")
            self.assertRegex(str(preview["staged_tree_sha256"]), r"^[0-9a-f]{64}$")
            self.assertRegex(str(preview["confirmation"]), r"^[0-9a-f]{64}$")
            self.assertIn("candidate_universe", preview)
            self.assertIn("reviewed_papers", preview)
            self.assertIn("selected", cast(dict[str, object], preview["selection"]))
            self.assertIn("scores", cast(dict[str, object], preview["selection"]))
            self.assertTrue(cast(dict[str, object], preview["dossier"])["content_changed"])

            with self.assertRaisesRegex(AuditCapsuleError, "confirmation|stale"):
                confirm_episode_replacement(
                    root,
                    new_fixture.episode,
                    logical_episode,
                    confirmation="0" * 64,
                )

            self.assertEqual(_tree_bytes(final_episode), old_bytes)
            self.assertEqual(_tree_bytes(new_fixture.episode), staged_bytes)

    def test_replacement_confirmation_rejects_staged_or_existing_tree_changes(self) -> None:
        for changed_tree in ("staged", "existing"):
            with self.subTest(changed_tree=changed_tree), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                old_transaction, old_fixture = self._finalized_transaction_fixture(
                    root,
                    f"old-stale-{changed_tree}",
                )
                logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
                final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
                _new_transaction, new_fixture = self._finalized_transaction_fixture(
                    root,
                    f"new-stale-{changed_tree}",
                    reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
                )
                preview = preview_episode_replacement(root, new_fixture.episode, logical_episode)
                changed = new_fixture.episode if changed_tree == "staged" else final_episode
                (changed / "operator-note.txt").write_text("changed after preview\n", encoding="utf-8")
                existing_bytes = _tree_bytes(final_episode)
                staged_bytes = _tree_bytes(new_fixture.episode)

                with self.assertRaisesRegex(AuditCapsuleError, "confirmation|stale|changed"):
                    confirm_episode_replacement(
                        root,
                        new_fixture.episode,
                        logical_episode,
                        confirmation=str(preview["confirmation"]),
                    )

                self.assertEqual(_tree_bytes(final_episode), existing_bytes)
                self.assertEqual(_tree_bytes(new_fixture.episode), staged_bytes)

    def test_token_confirmed_replacement_preserves_every_staged_byte(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old-token-confirm")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
            _new_transaction, new_fixture = self._finalized_transaction_fixture(
                root,
                "new-token-confirm",
                reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
                dossier_text="# Exact staged bytes\n",
            )
            expected = _tree_bytes(new_fixture.episode)
            preview = preview_episode_replacement(root, new_fixture.episode, logical_episode)

            published = confirm_episode_replacement(
                root,
                new_fixture.episode,
                logical_episode,
                confirmation=str(preview["confirmation"]),
            )

            self.assertEqual(published, final_episode)
            self.assertEqual(_tree_bytes(final_episode), expected)

    def test_replacement_diff_path_cannot_alias_final_or_staged_episode_files(self) -> None:
        for target_kind in ("final", "staged"):
            for approved in (False, True):
                with (
                    self.subTest(target_kind=target_kind, approved=approved),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    root = Path(tmp)
                    old_transaction, old_fixture = self._finalized_transaction_fixture(
                        root,
                        f"old-diff-alias-{target_kind}-{approved}",
                    )
                    logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
                    final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
                    new_transaction, new_fixture = self._finalized_transaction_fixture(
                        root,
                        f"new-diff-alias-{target_kind}-{approved}",
                        reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
                    )
                    old_bytes = _tree_bytes(final_episode)
                    new_bytes = _tree_bytes(new_fixture.episode)
                    target = (
                        final_episode / "manifest.json"
                        if target_kind == "final"
                        else new_fixture.episode / "manifest.json"
                    )

                    with self.assertRaisesRegex(AuditCapsuleError, "replacement diff path.*replacement-diffs"):
                        publish_replacement_episode(
                            root,
                            new_fixture.episode,
                            logical_episode,
                            approved=approved,
                            diff_path=target.relative_to(root),
                        )

                    self.assertEqual(_tree_bytes(final_episode), old_bytes)
                    self.assertEqual(_tree_bytes(new_fixture.episode), new_bytes)
                    self.assertTrue(new_transaction.staging_root.exists())

    def test_replacement_diff_atomic_write_failure_preserves_existing_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old-diff-atomic")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            publish_staged_episode(root, old_fixture.episode, logical_episode)
            _new_transaction, new_fixture = self._finalized_transaction_fixture(
                root,
                "new-diff-atomic",
                reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
            )
            diff_path = root / ".paper-radio/replacement-diffs/frontier.json"
            diff_path.parent.mkdir(parents=True)
            original_bytes = b"previous approved preview\n"
            diff_path.write_bytes(original_bytes)
            real_replace = os.replace

            def fail_diff_replace(
                source: Path | str,
                destination: Path | str,
                **keywords: object,
            ) -> None:
                if Path(destination).name == diff_path.name:
                    raise OSError("injected atomic diff replacement failure")
                cast(Any, real_replace)(source, destination, **keywords)

            with (
                patch("paper_radio.episodes.audit_capsule.os.replace", side_effect=fail_diff_replace),
                self.assertRaisesRegex(OSError, "injected atomic diff replacement failure"),
            ):
                prepare_episode_replacement(
                    root,
                    new_fixture.episode,
                    logical_episode,
                    diff_path=diff_path.relative_to(root),
                )

            self.assertEqual(diff_path.read_bytes(), original_bytes)
            self.assertEqual(list(diff_path.parent.glob(".frontier.json.*")), [])

    def test_replacement_diff_namespace_rejects_directory_and_symlink_aliases(self) -> None:
        for case in ("namespace-directory", "symlink-parent", "symlink-node"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "project"
                outside = Path(tmp) / "outside"
                root.mkdir()
                outside.mkdir()
                paper_radio_root = root / ".paper-radio"
                paper_radio_root.mkdir()
                namespace = paper_radio_root / "replacement-diffs"
                if case == "namespace-directory":
                    target = namespace
                elif case == "symlink-parent":
                    namespace.mkdir()
                    (namespace / "linked").symlink_to(outside, target_is_directory=True)
                    target = namespace / "linked/frontier.json"
                else:
                    namespace.mkdir()
                    outside_target = outside / "outside.json"
                    outside_target.write_bytes(b"outside bytes\n")
                    target = namespace / "frontier.json"
                    target.symlink_to(outside_target)

                with self.assertRaisesRegex(AuditCapsuleError, "replacement diff|unsafe parent"):
                    audit_module._write_replacement_diff(
                        root,
                        target.relative_to(root),
                        {"schema_version": 1},
                    )

                if case == "symlink-node":
                    self.assertEqual((outside / "outside.json").read_bytes(), b"outside bytes\n")

    def test_replacement_preview_detects_same_id_universe_and_review_content_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old-content")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            publish_staged_episode(root, old_fixture.episode, logical_episode)

            new_transaction = EpisodePublicationTransaction(root, "new-content", seed_paths=["config"])
            new_fixture = AuditCapsuleFixture(new_transaction.staging_root)
            changed_universe = new_fixture.universe()
            candidate_rows = cast(list[dict[str, object]], changed_universe["papers"])
            candidate_rows[0]["query_memberships"] = ["machine_learning"]
            changed_universe["candidate_id_rows_sha256"] = _canonical_sha256(candidate_rows)
            new_fixture.write_universe(changed_universe)
            changed_review_path = new_fixture.root / new_fixture.review_paths[0]
            changed_review = json.loads(changed_review_path.read_text(encoding="utf-8"))
            changed_review["one_line_claim"] = (
                "The revised review identifies a narrower, testable scientific claim for the same paper."
            )
            changed_review_path.write_text(json.dumps(changed_review, indent=2) + "\n", encoding="utf-8")
            new_fixture.stage()
            new_fixture.write_downstream()
            summary, usage_path = new_fixture.usage()
            finalize_audit_capsule(
                new_fixture.root,
                new_fixture.episode.relative_to(new_fixture.root),
                summary,
                usage_path,
                "codex",
            )

            diff = prepare_episode_replacement(root, new_fixture.episode, logical_episode)
            universe_diff = cast(dict[str, object], diff["candidate_universe"])
            reviewed_diff = cast(dict[str, object], diff["reviewed_papers"])

            self.assertEqual(universe_diff["before_ids"], universe_diff["after_ids"])
            self.assertTrue(universe_diff["changed"])
            self.assertFalse(universe_diff["membership_changed"])
            self.assertNotEqual(universe_diff["before_sha256"], universe_diff["after_sha256"])
            self.assertEqual(universe_diff["changed_candidate_ids"], [new_fixture.reviewed_ids[0]])
            self.assertEqual(reviewed_diff["before_ids"], reviewed_diff["after_ids"])
            self.assertFalse(reviewed_diff["membership_changed"])
            self.assertTrue(reviewed_diff["changed"])
            self.assertNotEqual(reviewed_diff["before_sha256"], reviewed_diff["after_sha256"])
            self.assertEqual(reviewed_diff["changed_paper_ids"], [new_fixture.reviewed_ids[0]])

    def test_approved_replacement_publishes_exact_tree_and_exchange_failure_preserves_both(self) -> None:
        for inject_failure in (False, True):
            with self.subTest(inject_failure=inject_failure), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old")
                logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
                final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
                old_bytes = _tree_bytes(final_episode)
                new_transaction, new_fixture = self._finalized_transaction_fixture(
                    root,
                    "new",
                    reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
                    dossier_text="# Replacement dossier\n",
                )
                new_bytes = _tree_bytes(new_fixture.episode)

                if inject_failure:
                    try:
                        with (
                            patch.object(
                                audit_module,
                                "_native_anchored_rename",
                                side_effect=OSError("injected exchange failure"),
                            ),
                            self.assertRaisesRegex(RuntimeError, "exchange.*no replacement was committed"),
                        ):
                            publish_replacement_episode(
                                root,
                                new_fixture.episode,
                                logical_episode,
                                approved=True,
                            )
                    except AuditCapsuleError as error:
                        self.fail(f"native exchange failure was mislabeled as an anchoring failure: {error}")
                    self.assertEqual(_tree_bytes(final_episode), old_bytes)
                    self.assertEqual(_tree_bytes(new_fixture.episode), new_bytes)
                    self.assertTrue(new_transaction.staging_root.exists())
                else:
                    published = publish_replacement_episode(
                        root,
                        new_fixture.episode,
                        logical_episode,
                        approved=True,
                    )
                    self.assertEqual(published, final_episode)
                    self.assertEqual(_tree_bytes(final_episode), new_bytes)
                    self.assertFalse(new_transaction.staging_root.exists())

    def test_replacement_never_exposes_missing_public_path_at_commit_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old-window")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
            _new_transaction, new_fixture = self._finalized_transaction_fixture(
                root,
                "new-window",
                reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
            )
            real_native_rename = audit_module._native_anchored_rename
            public_path_was_absent = False
            observed_exchange = False

            def observe_exchange(*arguments: object, **keywords: object) -> None:
                nonlocal observed_exchange, public_path_was_absent
                cast(Any, real_native_rename)(*arguments, **keywords)
                observed_exchange = bool(keywords.get("exchange"))
                public_path_was_absent = public_path_was_absent or not final_episode.exists()

            with patch.object(audit_module, "_native_anchored_rename", side_effect=observe_exchange):
                published = publish_replacement_episode(
                    root,
                    new_fixture.episode,
                    logical_episode,
                    approved=True,
                )

            self.assertEqual(published, final_episode)
            self.assertTrue(observed_exchange)
            self.assertFalse(public_path_was_absent)

    def test_replacement_destination_substitution_at_native_boundary_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old-substitution")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
            old_bytes = _tree_bytes(final_episode)
            new_transaction, new_fixture = self._finalized_transaction_fixture(
                root,
                "new-substitution",
                reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
            )
            new_bytes = _tree_bytes(new_fixture.episode)
            retained_old_episode = final_episode.with_name(f"{final_episode.name}-validated")
            real_native_rename = audit_module._native_anchored_rename

            def substitute_destination_then_exchange(*arguments: object, **keywords: object) -> None:
                final_episode.rename(retained_old_episode)
                final_episode.mkdir()
                (final_episode / "unapproved.txt").write_text("not the approved destination\n", encoding="utf-8")
                cast(Any, real_native_rename)(*arguments, **keywords)

            with (
                patch.object(
                    audit_module,
                    "_native_anchored_rename",
                    side_effect=substitute_destination_then_exchange,
                ),
                self.assertRaisesRegex(AuditCapsuleError, "destination.*identity|approved.*destination.*changed"),
            ):
                publish_replacement_episode(
                    root,
                    new_fixture.episode,
                    logical_episode,
                    approved=True,
                )

            self.assertEqual(_tree_bytes(retained_old_episode), old_bytes)
            self.assertEqual(_tree_bytes(new_fixture.episode), new_bytes)
            self.assertEqual(
                _tree_bytes(final_episode),
                {"unapproved.txt": b"not the approved destination\n"},
            )
            self.assertTrue(new_transaction.staging_root.exists())

    def test_committed_replacement_returns_success_and_retains_old_episode_when_cleanup_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_transaction, old_fixture = self._finalized_transaction_fixture(root, "old-cleanup")
            logical_episode = old_fixture.episode.relative_to(old_transaction.staging_root)
            final_episode = publish_staged_episode(root, old_fixture.episode, logical_episode)
            old_bytes = _tree_bytes(final_episode)
            new_transaction, new_fixture = self._finalized_transaction_fixture(
                root,
                "new-cleanup",
                reviewed_ids=["arxiv-2607.00001", "arxiv-2607.00003"],
            )
            staged_episode = new_fixture.episode
            new_bytes = _tree_bytes(staged_episode)

            try:
                with (
                    patch.object(
                        audit_module,
                        "_remove_successful_transaction",
                        side_effect=OSError("injected cleanup failure"),
                    ),
                    self.assertWarnsRegex(RuntimeWarning, "replacement committed.*cleanup.*staging"),
                ):
                    published = publish_replacement_episode(
                        root,
                        staged_episode,
                        logical_episode,
                        approved=True,
                    )
            except OSError as error:
                self.fail(f"cleanup failure escaped after committed replacement: {error}")

            self.assertEqual(published, final_episode)
            self.assertEqual(_tree_bytes(final_episode), new_bytes)
            self.assertEqual(_tree_bytes(staged_episode), old_bytes)
            self.assertTrue(new_transaction.staging_root.exists())

    def test_stage_uses_the_same_validated_candidate_and_review_byte_buffers(self) -> None:
        for source_kind in ("candidate", "review"):
            with self.subTest(source_kind=source_kind), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                original_read_json = audit_module._read_json
                hook_called = False
                validated_bytes: bytes | None = None

                if source_kind == "candidate":
                    source_path = fixture.universe_path
                    swapped = fixture.universe()
                    swapped["preset"] = {**swapped["preset"], "name": "swapped-frontier"}  # type: ignore[arg-type]
                    swapped_bytes = (json.dumps(swapped, indent=2, sort_keys=True) + "\n").encode()
                else:
                    paper_id = fixture.reviewed_ids[0]
                    source_path = fixture.root / "data" / "reviews" / f"{paper_id}.json"
                    swapped = json.loads(source_path.read_text(encoding="utf-8"))
                    swapped["verdict"] = (
                        "A changed but still substantive verdict that must not replace the bytes already validated."
                    )
                    swapped_bytes = (json.dumps(swapped, indent=2) + "\n").encode()

                def swap_after_parse(
                    path: Path,
                    label: str,
                    original=original_read_json,
                    target=source_path,
                    replacement=swapped_bytes,
                    kind=source_kind,
                ) -> object:
                    nonlocal hook_called, validated_bytes
                    parsed = original(path, label)
                    if path == target:
                        hook_called = True
                        validated_bytes = replacement if kind == "candidate" else target.read_bytes()
                        target.write_bytes(replacement)
                        if kind == "candidate":
                            return json.loads(replacement)
                    return parsed

                with patch("paper_radio.episodes.audit_capsule._read_json", side_effect=swap_after_parse):
                    paths = fixture.stage()

                staged_path = (
                    paths.candidate_universe
                    if source_kind == "candidate"
                    else paths.reviews_dir / f"{fixture.reviewed_ids[0]}.json"
                )
                expected = validated_bytes if hook_called else source_path.read_bytes()
                self.assertEqual(staged_path.read_bytes(), expected)

    def test_public_paths_are_frozen_and_use_the_episode_audit_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")
            (root / episode).mkdir(parents=True)

            paths = audit_capsule_paths(root, episode)

            self.assertEqual(paths.root, root / episode / "audit")
            self.assertEqual(paths.candidate_universe.name, "candidate_universe.json")
            self.assertEqual(paths.reviewed_papers.name, "reviewed_papers.json")
            self.assertEqual(paths.reviews_dir.name, "reviews")
            self.assertEqual(paths.selection.name, "episode_selection.json")
            self.assertEqual(paths.run_receipt.name, "run_receipt.json")
            with self.assertRaises(AttributeError):
                paths.root = root  # type: ignore[misc]

    def test_stage_copies_complete_exact_evidence_and_compact_snapshots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            source_universe = fixture.universe_path.read_bytes()
            source_reviews = {
                paper_id: (fixture.root / "data" / "reviews" / f"{paper_id}.json").read_bytes()
                for paper_id in fixture.reviewed_ids
            }

            paths = fixture.stage()

            self.assertEqual(paths.candidate_universe.read_bytes(), source_universe)
            for paper_id, contents in source_reviews.items():
                self.assertEqual((paths.reviews_dir / f"{paper_id}.json").read_bytes(), contents)
            self.assertFalse(paths.run_receipt.exists())
            snapshots = json.loads(paths.reviewed_papers.read_text(encoding="utf-8"))
            self.assertEqual([row["paper_id"] for row in snapshots], fixture.reviewed_ids)
            first = snapshots[0]
            self.assertEqual(first["source_query_memberships"], ["machine_learning", "artificial_intelligence"])
            self.assertEqual(
                first["source_version_id"],
                f"2607.00001@sha256:{_sha256(b'pdf-arxiv-2607.00001')}",
            )
            self.assertEqual(first["review_path"], "reviews/arxiv-2607.00001.json")
            self.assertEqual(first["pdf_sha256"], _sha256(b"pdf-arxiv-2607.00001"))
            self.assertEqual(
                first["full_text_sha256"],
                _sha256(b"full text arxiv-2607.00001\n"),
            )
            forbidden = {
                "abstract",
                "local_pdf_path",
                "full_text_path",
                "trusted_orgs",
                "author_affiliations",
                "hf_daily_upvotes",
            }
            self.assertTrue(forbidden.isdisjoint(first))
            staged_selection = paths.selection.read_text(encoding="utf-8")
            self.assertEqual(json.loads(staged_selection), fixture.selection())
            self.assertTrue(staged_selection.endswith("\n"))

    def test_identical_second_stage_is_byte_stable_and_partial_stage_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            before = {
                path.relative_to(paths.root): path.read_bytes() for path in paths.root.rglob("*") if path.is_file()
            }

            repeated = fixture.stage()

            after = {
                path.relative_to(paths.root): path.read_bytes() for path in paths.root.rglob("*") if path.is_file()
            }
            self.assertEqual(repeated, paths)
            self.assertEqual(after, before)

            redirected_review = paths.reviews_dir / f"{fixture.reviewed_ids[0]}.json"
            outside_review = fixture.root / "redirected-review.json"
            outside_review.write_bytes(redirected_review.read_bytes())
            redirected_review.unlink()
            redirected_review.symlink_to(outside_review)
            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                fixture.stage()

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = audit_capsule_paths(fixture.root, fixture.episode.relative_to(fixture.root))
            paths.root.mkdir()
            paths.candidate_universe.write_text("partial", encoding="utf-8")
            with self.assertRaisesRegex(AuditCapsuleError, "partial or conflicting"):
                fixture.stage()
            self.assertEqual(paths.candidate_universe.read_text(encoding="utf-8"), "partial")

    def test_stage_reports_missing_sources_without_leaving_partial_audit(self) -> None:
        cases = ("candidate", "paper", "review", "selection")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                if case == "candidate":
                    fixture.universe_path.unlink()
                elif case == "paper":
                    (fixture.root / "data" / "papers" / f"{fixture.reviewed_ids[0]}.json").unlink()
                elif case == "review":
                    (fixture.root / "data" / "reviews" / f"{fixture.reviewed_ids[0]}.json").unlink()
                else:
                    fixture.selection_path.unlink()
                with self.assertRaisesRegex(AuditCapsuleError, "missing"):
                    fixture.stage()
                self.assertFalse((fixture.episode / "audit").exists())

    def test_stage_rejects_review_and_paper_identity_mismatches(self) -> None:
        for case in ("review", "paper"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                if case == "review":
                    path = fixture.root / "data" / "reviews" / f"{fixture.reviewed_ids[0]}.json"
                else:
                    path = fixture.root / "data" / "papers" / f"{fixture.reviewed_ids[0]}.json"
                record = json.loads(path.read_text(encoding="utf-8"))
                record["paper_id"] = "arxiv-wrong-id"
                path.write_text(json.dumps(record), encoding="utf-8")
                with self.assertRaisesRegex(AuditCapsuleError, "paper_id"):
                    fixture.stage()

    def test_stage_rejects_reviewed_paper_absent_from_valid_universe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            universe = fixture.universe()
            universe["papers"] = universe["papers"][:1]  # type: ignore[index]
            universe["deduplicated_count"] = 1
            universe["eligible_count"] = 1
            universe["candidate_id_rows_sha256"] = _canonical_sha256(universe["papers"])
            fixture.write_universe(universe)

            with self.assertRaisesRegex(AuditCapsuleError, "absent from candidate universe"):
                fixture.stage()

    def test_stage_rejects_invalid_universe_schema_and_metadata(self) -> None:
        mutations = {
            "schema": ("schema_version", 9, "schema_version"),
            "listing": ("listing_date", "2026-07-11", "listing_date"),
            "digest": ("candidate_id_rows_sha256", "0" * 64, "candidate_id_rows_sha256"),
            "bounds": ("submitted_at_start", "2026-07-01T18:00:00Z", "announcement batch"),
        }
        for name, (field, value, message) in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                universe = fixture.universe()
                universe[field] = value
                fixture.write_universe(universe)
                with self.assertRaisesRegex(AuditCapsuleError, message):
                    fixture.stage()

    def test_selection_must_exactly_partition_ordered_review_ids(self) -> None:
        cases = {
            "overlap": (
                lambda value: value["rejected_papers"].append(
                    {
                        "paper_id": fixture.reviewed_ids[0],
                        "rejection_rationale": "A concrete duplicate decision reason.",
                    }
                ),
                "both select and reject",
            ),
            "duplicate": (
                lambda value: value["rejected_papers"].append(dict(value["rejected_papers"][0])),
                "repeats rejected paper_id",
            ),
            "extra": (
                lambda value: value["rejected_papers"].append(
                    {"paper_id": "arxiv-extra", "rejection_rationale": "A concrete extra decision reason."}
                ),
                "unknown paper_id",
            ),
            "unaccounted": (
                lambda value: value.__setitem__("rejected_papers", []),
                "select or reject every reviewed paper",
            ),
            "blank": (
                lambda value: value["rejected_papers"][0].__setitem__("rejection_rationale", "   "),
                "rejection_rationale",
            ),
            "review-order": (
                lambda value: value.__setitem__("review_paths", list(reversed(value["review_paths"]))),
                "review_paths must preserve reviewed paper order",
            ),
        }
        for name, (mutate, message) in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                selection = fixture.selection()
                mutate(selection)
                fixture.write_selection(selection)
                with self.assertRaisesRegex(AuditCapsuleError, message):
                    fixture.stage()

    def test_stage_rejects_duplicate_requested_review_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            with self.assertRaisesRegex(AuditCapsuleError, "duplicate reviewed paper ID"):
                stage_audit_capsule_evidence(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    fixture.universe_path,
                    [fixture.reviewed_ids[0], fixture.reviewed_ids[0]],
                    fixture.selection_path,
                )

    def test_source_hashes_are_optional_when_source_files_are_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp), ["arxiv-2607.00001"])
            paper_path = fixture.root / "data" / "papers" / "arxiv-2607.00001.json"
            paper = json.loads(paper_path.read_text(encoding="utf-8"))
            Path(fixture.root / paper["local_pdf_path"]).unlink()
            Path(fixture.root / paper["full_text_path"]).unlink()
            paths = fixture.stage()
            snapshot = json.loads(paths.reviewed_papers.read_text(encoding="utf-8"))[0]
            self.assertNotIn("pdf_sha256", snapshot)
            self.assertNotIn("full_text_sha256", snapshot)

    def test_stage_rejects_escaping_and_symlinked_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            outside = Path(tmp) / "outside"
            outside.mkdir()
            fixture = AuditCapsuleFixture(root)
            with self.assertRaisesRegex(AuditCapsuleError, "must not contain '..'"):
                audit_capsule_paths(root, Path("episodes/2026-07-10/../outside"))
            outside_selection = outside / "selection.json"
            outside_selection.write_bytes(fixture.selection_path.read_bytes())
            with self.assertRaisesRegex(AuditCapsuleError, "outside project root"):
                stage_audit_capsule_evidence(
                    root,
                    fixture.episode.relative_to(root),
                    fixture.universe_path,
                    fixture.reviewed_ids,
                    outside_selection,
                )
            redirected = root / "episodes" / "2026-07-11"
            redirected.symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                audit_capsule_paths(root, Path("episodes/2026-07-11/episode"))

    def test_finalize_builds_deterministic_receipt_from_real_usage_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()

            finalized = finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            first_bytes = finalized.run_receipt.read_bytes()
            receipt = json.loads(first_bytes)
            self.assertEqual(receipt["schema_version"], 1)
            self.assertEqual(receipt["episode_id"], "episode-2026-07-10-01-frontier-ml-roundup")
            self.assertEqual(receipt["listing_date"], "2026-07-10")
            expected_commit = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=fixture.root,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            self.assertEqual(receipt["executed_at"], "2026-07-12T22:00:00Z")
            self.assertEqual(receipt["source_git"], {"commit": expected_commit, "dirty": False})
            self.assertEqual(receipt["validation_status"], "valid")
            self.assertNotIn("audit/run_receipt.json", receipt["artifact_sha256"])
            self.assertTrue(receipt["artifact_sha256"])
            self.assertTrue(all(len(digest) == 64 for digest in receipt["artifact_sha256"].values()))
            self.assertTrue(all(job["input_sha256"] and job["output_sha256"] for job in receipt["jobs"]))
            finalized_snapshots = json.loads(paths.reviewed_papers.read_text(encoding="utf-8"))
            self.assertEqual(
                [snapshot["review_status"] for snapshot in finalized_snapshots],
                ["executed", "executed"],
            )
            self.assertEqual(validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)), [])

            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            self.assertEqual(paths.run_receipt.read_bytes(), first_bytes)

    def test_finalize_hashes_mutable_staged_inputs_from_the_original_project_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            schedule = root / "config/arxiv_announcement_schedule.yaml"
            schedule.parent.mkdir(parents=True)
            schedule.write_text(
                'timezone: "America/New_York"\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: {}\n',
                encoding="utf-8",
            )
            vocab = root / "data/memory/vocab.json"
            vocab.parent.mkdir(parents=True)
            vocab.write_text('{"tags":{}}\n', encoding="utf-8")
            angle_index = root / "data/series/episode_angles.jsonl"
            angle_index.parent.mkdir(parents=True)
            original_angle_bytes = b'{"episode_id":"prior-episode"}\n'
            angle_index.write_bytes(original_angle_bytes)
            (root / ".gitignore").write_text(".paper-radio/\n", encoding="utf-8")
            for command in (
                ["git", "init"],
                ["git", "config", "user.email", "audit@example.test"],
                ["git", "config", "user.name", "Audit Fixture"],
                ["git", "add", "."],
                ["git", "commit", "-m", "original inputs"],
            ):
                subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)

            transaction = EpisodePublicationTransaction(root, "mutable-input")
            fixture = AuditCapsuleFixture(transaction.staging_root)
            paths = fixture.stage()
            fixture.write_downstream()
            with patch.object(AuditCapsuleFixture, "_initialize_git_repository"):
                summary, usage_path = fixture.usage()
            dossier_manifest = transaction.staging_root / job_contract("source_dossier").manifest_relpath
            manifest_rows = [json.loads(line) for line in dossier_manifest.read_text(encoding="utf-8").splitlines()]
            dossier_job = next(row for row in manifest_rows if row["kind"] == "source_dossier")
            dossier_job["input_paths"].append("data/series/episode_angles.jsonl")
            dossier_manifest.write_text(
                "".join(json.dumps(row) + "\n" for row in manifest_rows),
                encoding="utf-8",
            )
            staged_angle_index = transaction.staging_root / "data/series/episode_angles.jsonl"
            staged_angle_index.write_bytes(
                original_angle_bytes + b'{"episode_id":"current-episode"}\n'
            )

            finalize_audit_capsule(
                transaction.staging_root,
                fixture.episode.relative_to(transaction.staging_root),
                summary,
                usage_path,
                "codex",
            )

            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            dossier_receipt = next(job for job in receipt["jobs"] if job["kind"] == "source_dossier")
            self.assertEqual(
                dossier_receipt["input_sha256"]["data/series/episode_angles.jsonl"],
                hashlib.sha256(original_angle_bytes).hexdigest(),
            )

    def test_finalize_ignores_caller_git_and_time_fields_and_detects_real_dirty_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            summary.update(
                {
                    "executed_at": "2000-01-01T00:00:00Z",
                    "source_git_commit": "f" * 40,
                    "source_git_dirty": False,
                }
            )
            (fixture.episode / "memory_note.md").write_text("# Dirty memory note\n", encoding="utf-8")

            paths = finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )

            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            actual_commit = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=fixture.root,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            self.assertEqual(receipt["executed_at"], "2026-07-12T22:00:00Z")
            self.assertEqual(receipt["source_git"], {"commit": actual_commit, "dirty": True})

    def test_finalize_binds_usage_and_manifest_digests_to_the_parsed_buffers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            original_load_usage = audit_module._load_usage_records

            def swap_usage_after_parse(root: Path, path: Path, agent: str):
                result = original_load_usage(root, path, agent)
                path.write_text('{"malformed":', encoding="utf-8")
                return result

            with patch.object(
                audit_module,
                "_load_usage_records",
                side_effect=swap_usage_after_parse,
            ):
                with self.assertRaisesRegex(AuditCapsuleError, "usage log"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            usage_rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
            dossier_usage = next(row for row in usage_rows if row["kind"] == "source_dossier")
            dossier_manifest = fixture.root / dossier_usage["manifest_path"]
            original_load_manifest = audit_module._load_validated_job_manifest
            swapped = False

            def swap_manifest_after_parse(root: Path, path: Path, cache):
                nonlocal swapped
                result = original_load_manifest(root, path, cache)
                if path == dossier_manifest and not swapped:
                    swapped = True
                    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
                    dossier_job = next(row for row in rows if row["job_id"] == dossier_usage["job_id"])
                    dossier_job["input_paths"] = list(reversed(dossier_job["input_paths"]))
                    path.write_text(
                        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
                        encoding="utf-8",
                    )
                return result

            with patch.object(
                audit_module,
                "_load_validated_job_manifest",
                side_effect=swap_manifest_after_parse,
            ):
                with self.assertRaisesRegex(AuditCapsuleError, "manifest_sha256"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

    def test_historical_validation_rejects_optional_symlinks_without_reading_them(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            optional = fixture.episode / "memory_card_selection.json"
            outside = fixture.root.parent / f"{fixture.root.name}-outside-memory-card-selection.json"
            outside.write_bytes(optional.read_bytes())
            optional.unlink()
            optional.symlink_to(outside)

            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))

            self.assertTrue(
                any("memory_card_selection.json" in error and "symlink" in error for error in errors)
            )

            reviews = paths.reviews_dir
            outside_reviews = fixture.root.parent / f"{fixture.root.name}-outside-reviews"
            reviews.rename(outside_reviews)
            reviews.symlink_to(outside_reviews, target_is_directory=True)
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("reviews" in error and "symlink" in error for error in errors))

    def test_historical_validation_recomputes_available_job_digests_and_allows_marked_transient_absence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            runtime_review = fixture.root / "data" / "reviews" / f"{fixture.reviewed_ids[0]}.json"
            original_runtime_review = (paths.reviews_dir / f"{fixture.reviewed_ids[0]}.json").read_bytes()
            runtime_review.write_text('{"replaced":"by a later runtime run"}\n', encoding="utf-8")
            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )
            runtime_review.write_bytes(original_runtime_review)
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            receipt["jobs"][0]["output_sha256"][f"data/reviews/{fixture.reviewed_ids[0]}.json"] = "0" * 64
            paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("digest linkage is inconsistent" in error for error in errors))

            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            for path in (
                fixture.root / "data" / "reviews",
                fixture.root / "data" / "papers",
                fixture.root / "agent_jobs" / "manifests",
                fixture.root / "logs",
            ):
                if path.exists():
                    shutil.rmtree(path)
            for relative in ("script.json", "memory_card_selection.json", "memory_update.json"):
                (fixture.episode / relative).unlink(missing_ok=True)
            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )

    def test_historical_validation_ignores_mutated_transient_runtime_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            dossier_job = next(job for job in receipt["jobs"] if job["kind"] == "source_dossier")
            manifest_path = fixture.root / dossier_job["manifest_path"]
            with manifest_path.open("a", encoding="utf-8") as manifest_file:
                manifest_file.write(
                    json.dumps(
                        {
                            "job_id": "later-unrelated-dossier",
                            "kind": "source_dossier",
                            "input_paths": [
                                fixture.episode.relative_to(fixture.root).joinpath("manifest.json").as_posix()
                            ],
                            "output_path": fixture.episode.relative_to(fixture.root).joinpath("script.json").as_posix(),
                        }
                    )
                    + "\n"
                )
            usage_path.write_text('{"later":"run"}\n', encoding="utf-8")
            fixture.selection_path.write_bytes(fixture.selection_path.read_bytes() + b"\n")
            runtime_review = fixture.root / "data" / "reviews" / f"{fixture.reviewed_ids[0]}.json"
            runtime_review.write_text('{"later":"review"}\n', encoding="utf-8")

            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )

    def test_historical_validation_ignores_stale_transient_episode_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            (fixture.episode / "script.json").write_text(
                json.dumps({"supporting_papers": ["arxiv-later-run"]}) + "\n",
                encoding="utf-8",
            )

            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )

    def test_historical_validation_ignores_transient_usage_log_filesystem_type(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            usage_path.unlink()
            usage_path.mkdir()

            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO files are not supported on this platform")
    def test_safe_regular_file_reader_rejects_fifo_without_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fifo = root / "usage.jsonl"
            os.mkfifo(fifo)
            command = (
                "from pathlib import Path; "
                "from paper_radio.episodes.audit_capsule import AuditCapsuleError, _read_regular_bytes; "
                f"root = Path({str(root)!r}); fifo = Path({str(fifo)!r}); "
                "\ntry:\n _read_regular_bytes(root, fifo, 'run receipt usage log')"
                "\nexcept AuditCapsuleError as error:\n print(error)"
            )

            completed = subprocess.run(
                [sys.executable, "-c", command],
                cwd=Path(__file__).resolve().parents[1],
                check=True,
                capture_output=True,
                text=True,
                timeout=2,
            )

            self.assertIn("regular file", completed.stdout)

    def test_historical_validation_safe_resolves_and_binds_job_paths(self) -> None:
        cases = (
            ("manifest-parent", "manifest_path", "parent", "must not contain '..'"),
            ("output-parent", "output_path", "parent", "must not contain '..'"),
            ("manifest-absolute", "manifest_path", "absolute", "project-relative"),
            ("output-absolute", "output_path", "absolute", "project-relative"),
            ("manifest-symlink", "manifest_path", "symlink", "symlink"),
            ("output-symlink", "output_path", "symlink", "symlink"),
            ("manifest-safe-wrong", "manifest_path", "safe-wrong", "does not match job kind"),
            ("output-safe-wrong", "output_path", "safe-wrong", "output_sha256"),
        )
        for name, field, mutation, message in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
                receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
                job = next(item for item in receipt["jobs"] if item["kind"] == "source_dossier")
                if mutation == "parent":
                    job[field] = "../../outside.jsonl"
                elif mutation == "absolute":
                    job[field] = str(fixture.root / job[field])
                elif mutation == "symlink":
                    link = fixture.root / f"linked-{field}"
                    link.symlink_to(fixture.root / job[field])
                    job[field] = link.relative_to(fixture.root).as_posix()
                elif field == "manifest_path":
                    other = next(item for item in receipt["jobs"] if item["kind"] == "review")
                    job[field] = other[field]
                else:
                    other = next(item for item in receipt["jobs"] if item["kind"] == "research_ideas")
                    job[field] = other[field]
                paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")

                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertTrue(any(message in error for error in errors), errors)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            for job in receipt["jobs"]:
                manifest_path = fixture.root / job["manifest_path"]
                self.assertEqual(job["manifest_sha256"], _sha256(manifest_path.read_bytes()))
            self.assertEqual(validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)), [])

    def test_historical_validation_replays_manifest_primary_output_and_global_identity(self) -> None:
        for mutation in ("primary-output", "duplicate-unrelated-id"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
                receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
                dossier_job = next(job for job in receipt["jobs"] if job["kind"] == "source_dossier")
                manifest_path = fixture.root / dossier_job["manifest_path"]
                if mutation == "primary-output":
                    dossier_path = next(
                        key for key in dossier_job["output_sha256"] if key.endswith("research_dossier.md")
                    )
                    dossier_job["output_path"] = dossier_path
                    message = "primary output_path"
                else:
                    duplicate = {
                        "job_id": "unrelated-duplicate",
                        "kind": "source_dossier",
                        "input_paths": [
                            fixture.episode.relative_to(fixture.root).joinpath("manifest.json").as_posix()
                        ],
                        "output_path": fixture.episode.relative_to(fixture.root).joinpath("script.json").as_posix(),
                    }
                    with manifest_path.open("a", encoding="utf-8") as manifest_file:
                        manifest_file.write(json.dumps(duplicate) + "\n")
                        manifest_file.write(json.dumps(duplicate) + "\n")
                    dossier_job["manifest_sha256"] = _sha256(manifest_path.read_bytes())
                    message = "duplicate job_id 'unrelated-duplicate'"
                paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")

                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertTrue(any(message in error for error in errors), errors)

    def test_failed_refinalize_preserves_existing_valid_receipt_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            previous = paths.run_receipt.read_bytes()
            valid_usage = usage_path.read_bytes()
            usage_path.write_text("{malformed\n", encoding="utf-8")

            with self.assertRaisesRegex(AuditCapsuleError, "malformed JSON"):
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )

            self.assertEqual(paths.run_receipt.read_bytes(), previous)
            usage_path.write_bytes(valid_usage)
            optional = fixture.episode / "memory_update.json"
            outside = fixture.root.parent / f"{fixture.root.name}-retry-memory-update.json"
            outside.write_bytes(optional.read_bytes())
            optional.unlink()
            optional.symlink_to(outside)
            with self.assertRaisesRegex(AuditCapsuleError, "symlink"):
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
            self.assertEqual(paths.run_receipt.read_bytes(), previous)

    def test_finalize_rolls_back_snapshot_and_receipt_as_one_transaction(self) -> None:
        phases = (
            ("snapshot-stage", "write", "reviewed_papers.json"),
            ("receipt-stage", "write", "run_receipt.json"),
            ("snapshot-replace", "replace", "reviewed_papers.json"),
            ("receipt-replace", "replace", "run_receipt.json"),
        )
        for initial_state in ("first", "refinalize"):
            for phase, operation, target_name in phases:
                with self.subTest(initial_state=initial_state, phase=phase), tempfile.TemporaryDirectory() as tmp:
                    fixture = AuditCapsuleFixture(Path(tmp))
                    paths = fixture.stage()
                    fixture.write_downstream()
                    summary, usage_path = fixture.usage()
                    if initial_state == "refinalize":
                        finalize_audit_capsule(
                            fixture.root,
                            fixture.episode.relative_to(fixture.root),
                            summary,
                            usage_path,
                            "codex",
                        )
                        rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
                        review = next(row for row in rows if row["kind"] == "review")
                        review["status"] = "reused"
                        review["usage_status"] = "reused"
                        review["usage"] = {}
                        review["elapsed_seconds"] = 0.0
                        usage_path.write_text(
                            "".join(json.dumps(row) + "\n" for row in rows),
                            encoding="utf-8",
                        )
                        summary["executed_call_count"] = cast(int, summary["executed_call_count"]) - 1
                        summary["reused_call_count"] = cast(int, summary["reused_call_count"]) + 1
                        totals = dict(cast(dict[str, int], summary["token_usage_totals"]))
                        totals["input_tokens"] -= 10
                        totals["output_tokens"] -= 2
                        summary["token_usage_totals"] = totals
                        summary["elapsed_seconds_total"] = cast(float, summary["elapsed_seconds_total"]) - 1.0
                    previous_snapshot = paths.reviewed_papers.read_bytes()
                    previous_receipt = paths.run_receipt.read_bytes() if paths.run_receipt.exists() else None

                    triggered = False
                    original_write_bytes = Path.write_bytes
                    original_replace = os.replace

                    def injected_write(
                        path: Path,
                        data: bytes,
                        *,
                        target: str = target_name,
                        failure_phase: str = phase,
                        original=original_write_bytes,
                    ) -> int:
                        nonlocal triggered
                        if not triggered and target in path.name:
                            triggered = True
                            original(path, b"partial")
                            raise OSError(f"injected {failure_phase} failure")
                        return original(path, data)

                    def injected_replace(
                        source: str | bytes | Path,
                        destination: str | bytes | Path,
                        *,
                        target: str = target_name,
                        failure_phase: str = phase,
                        original=original_replace,
                    ) -> None:
                        nonlocal triggered
                        if not triggered and Path(os.fsdecode(destination)).name == target:
                            triggered = True
                            raise OSError(f"injected {failure_phase} failure")
                        original(source, destination)

                    patch_target = (
                        patch.object(Path, "write_bytes", injected_write)
                        if operation == "write"
                        else patch("paper_radio.episodes.audit_capsule.os.replace", side_effect=injected_replace)
                    )
                    with patch_target, self.assertRaisesRegex(OSError, f"injected {phase} failure"):
                        finalize_audit_capsule(
                            fixture.root,
                            fixture.episode.relative_to(fixture.root),
                            summary,
                            usage_path,
                            "codex",
                        )

                    self.assertTrue(triggered)
                    self.assertEqual(paths.reviewed_papers.read_bytes(), previous_snapshot)
                    if previous_receipt is None:
                        self.assertFalse(paths.run_receipt.exists())
                    else:
                        self.assertEqual(paths.run_receipt.read_bytes(), previous_receipt)
                    self.assertEqual(list(paths.root.glob(".*.tmp")), [])
    def test_finalize_requires_manifest_usage_and_all_durable_downstream_outputs(self) -> None:
        cases = ("manifest", "usage", "dossier")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                if case == "manifest":
                    (fixture.episode / "manifest.json").unlink()
                elif case == "usage":
                    usage_path.unlink()
                else:
                    (fixture.episode / "notebooklm_bundle" / "research_dossier.md").unlink()
                with self.assertRaisesRegex(AuditCapsuleError, "missing"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )
                self.assertFalse(paths.run_receipt.exists())

    def test_finalize_rejects_malformed_or_inconsistent_usage_provenance(self) -> None:
        cases = ("malformed", "count", "model", "missing-job")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                rows = usage_path.read_text(encoding="utf-8").splitlines()
                if case == "malformed":
                    rows[0] = "{malformed"
                elif case == "count":
                    summary["call_count"] = 100
                elif case == "model":
                    row = json.loads(rows[0])
                    row["model"] = ""
                    rows[0] = json.dumps(row)
                else:
                    rows = [line for line in rows if "-dossier" not in line]
                    summary["call_count"] = len(rows)
                    summary["executed_call_count"] = len(rows) - 1
                    summary["token_usage_totals"] = {
                        "input_tokens": 10 * (len(rows) - 1),
                        "output_tokens": 2 * (len(rows) - 1),
                    }
                    summary["elapsed_seconds_total"] = float(len(rows) - 1)
                usage_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
                with self.assertRaises(AuditCapsuleError):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )
                self.assertFalse(paths.run_receipt.exists())

    def test_manifest_selection_order_and_structured_downstream_references_are_validated(self) -> None:
        cases = ("manifest-order", "angle-reference", "script-reference")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                if case == "manifest-order":
                    manifest_path = fixture.episode / "manifest.json"
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    manifest["paper_ids"] = list(reversed(fixture.reviewed_ids))
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                    message = "manifest paper_ids"
                elif case == "angle-reference":
                    angle_path = fixture.episode / "episode_angle.json"
                    angle = json.loads(angle_path.read_text(encoding="utf-8"))
                    angle["supporting_papers"] = ["arxiv-outside-reviewed-set"]
                    angle_path.write_text(json.dumps(angle), encoding="utf-8")
                    message = "outside reviewed set"
                else:
                    script_path = fixture.episode / "script.json"
                    script_path.write_text(
                        json.dumps({"supporting_papers": ["arxiv-outside-reviewed-set"]}),
                        encoding="utf-8",
                    )
                    message = "script.json references papers outside reviewed set"
                with self.assertRaisesRegex(AuditCapsuleError, message):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

    def test_selection_identity_must_match_manifest_during_finalize_and_historical_validation(self) -> None:
        for field in ("episode_id", "episode_type", "title"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                selection = json.loads(paths.selection.read_text(encoding="utf-8"))
                selection[field] = f"mismatched-{field}"
                paths.selection.write_text(json.dumps(selection), encoding="utf-8")
                summary, usage_path = fixture.usage()
                with self.assertRaisesRegex(AuditCapsuleError, field):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            selection = json.loads(paths.selection.read_text(encoding="utf-8"))
            selection["title"] = "Historical mismatch"
            paths.selection.write_text(json.dumps(selection), encoding="utf-8")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("selection title" in error for error in errors))

    def test_manifest_title_is_required_and_exact_during_finalize_and_historical_validation(self) -> None:
        for mutation in ("missing", "blank", "mismatch"):
            with self.subTest(phase="finalize", mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                fixture.stage()
                fixture.write_downstream()
                manifest_path = fixture.episode / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if mutation == "missing":
                    del manifest["title"]
                    message = "manifest title must be nonblank"
                elif mutation == "blank":
                    manifest["title"] = "   "
                    message = "manifest title must be nonblank"
                else:
                    manifest["title"] = "A different episode title"
                    message = "selection title must match manifest title"
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                summary, usage_path = fixture.usage()

                with self.assertRaisesRegex(AuditCapsuleError, message):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

            with self.subTest(phase="historical", mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
                manifest_path = fixture.episode / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if mutation == "missing":
                    del manifest["title"]
                    message = "manifest title must be nonblank"
                elif mutation == "blank":
                    manifest["title"] = "   "
                    message = "manifest title must be nonblank"
                else:
                    manifest["title"] = "A different episode title"
                    message = "selection title must match manifest title"
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertTrue(any(message in error for error in errors), errors)
                self.assertTrue(paths.run_receipt.exists())

    def test_required_job_ids_are_bound_to_expected_kinds_for_each_completion_profile(self) -> None:
        cases = (
            ("full-selection", False, "-selection", "memory_card_selection"),
            ("dossier-selection", True, "-selection", "memory_card_selection"),
            ("full-research", False, "-research-ideas", "promote_memory"),
            ("dossier-review", True, "review-", "memory_card_selection"),
        )
        for name, dossier_only, job_marker, wrong_kind in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                fixture.stage()
                fixture.write_downstream(dossier_only=dossier_only)
                summary, usage_path = fixture.usage(dossier_only=dossier_only)
                rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
                if job_marker == "review-":
                    row = next(item for item in rows if str(item["job_id"]).startswith(job_marker))
                else:
                    row = next(item for item in rows if str(item["job_id"]).endswith(job_marker))
                row["kind"] = wrong_kind
                manifest_path = fixture.root / row["manifest_path"]
                manifest_rows = [json.loads(line) for line in manifest_path.read_text(encoding="utf-8").splitlines()]
                manifest_job = next(item for item in manifest_rows if item["job_id"] == row["job_id"])
                manifest_job["kind"] = wrong_kind
                manifest_path.write_text(
                    "".join(json.dumps(item) + "\n" for item in manifest_rows),
                    encoding="utf-8",
                )
                usage_path.write_text("".join(json.dumps(item) + "\n" for item in rows), encoding="utf-8")

                with self.assertRaisesRegex(AuditCapsuleError, "expected kind"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                        dossier_only=dossier_only,
                    )

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            selection_job = next(job for job in receipt["jobs"] if str(job["job_id"]).endswith("-selection"))
            selection_job["kind"] = "memory_card_selection"
            paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")

            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("expected kind" in error for error in errors), errors)

    def test_finalize_rejects_kind_specific_manifest_identity_drift(self) -> None:
        cases = (
            ("dossier-episode", 1, "source_dossier", "episode_id", "wrong-episode"),
            (
                "dossier-includes-rejected",
                1,
                "source_dossier",
                "paper_ids",
                ["arxiv-2607.00001", "arxiv-2607.00002"],
            ),
            ("dossier-omits-selected", 1, "source_dossier", "paper_ids", []),
            (
                "dossier-reorders-selected",
                2,
                "source_dossier",
                "paper_ids",
                ["arxiv-2607.00002", "arxiv-2607.00001"],
            ),
            ("review-paper", 1, "review", "paper_id", "arxiv-2607.99999"),
            (
                "selection-reviewed-order",
                1,
                "episode_selection",
                "paper_ids",
                ["arxiv-2607.00002", "arxiv-2607.00001"],
            ),
            (
                "selection-review-path-order",
                1,
                "episode_selection",
                "review_paths",
                ["data/reviews/arxiv-2607.00002.json", "data/reviews/arxiv-2607.00001.json"],
            ),
        )
        for name, selected_count, kind, field, value in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp), selected_count=selected_count)
                fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
                usage_row = next(row for row in rows if row["kind"] == kind)
                manifest_path = fixture.root / usage_row["manifest_path"]
                manifest_rows = [json.loads(line) for line in manifest_path.read_text(encoding="utf-8").splitlines()]
                manifest_row = next(row for row in manifest_rows if row["job_id"] == usage_row["job_id"])
                manifest_row[field] = value
                manifest_path.write_text(
                    "".join(json.dumps(row) + "\n" for row in manifest_rows),
                    encoding="utf-8",
                )

                with self.assertRaisesRegex(AuditCapsuleError, "identity"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

    def test_historical_receipt_identity_is_durable_without_transient_manifests(self) -> None:
        cases = (
            ("dossier-episode", "source_dossier", "episode_id", "wrong-episode"),
            (
                "dossier-paper-set",
                "source_dossier",
                "paper_ids",
                ["arxiv-2607.00001", "arxiv-2607.00002"],
            ),
            ("review-paper", "review", "paper_id", "arxiv-2607.99999"),
            (
                "selection-reviewed-order",
                "episode_selection",
                "paper_ids",
                ["arxiv-2607.00002", "arxiv-2607.00001"],
            ),
            (
                "selection-review-path-order",
                "episode_selection",
                "review_paths",
                ["data/reviews/arxiv-2607.00002.json", "data/reviews/arxiv-2607.00001.json"],
            ),
        )
        for name, kind, field, value in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
                receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
                shutil.rmtree(fixture.root / "agent_jobs" / "manifests")
                receipt_job = next(job for job in receipt["jobs"] if job["kind"] == kind)
                receipt_job[field] = value
                paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")

                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertTrue(any("identity" in error for error in errors), errors)

    def test_extra_episode_jobs_receive_the_same_authoritative_identity_contract(self) -> None:
        for mutation in ("episode", "paper-order", "review-path-order"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp), selected_count=2)
                fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
                source_usage = next(row for row in rows if row["kind"] == "source_dossier")
                extra_usage = {**source_usage, "job_id": f"{source_usage['job_id']}-extra"}
                rows.append(extra_usage)
                manifest_path = fixture.root / source_usage["manifest_path"]
                manifest_rows = [json.loads(line) for line in manifest_path.read_text(encoding="utf-8").splitlines()]
                source_job = next(row for row in manifest_rows if row["job_id"] == source_usage["job_id"])
                extra_job = {**source_job, "job_id": extra_usage["job_id"]}
                if mutation == "episode":
                    extra_job["episode_id"] = "wrong-episode"
                elif mutation == "paper-order":
                    extra_job["paper_ids"] = list(reversed(extra_job["paper_ids"]))
                else:
                    extra_job["review_paths"] = list(reversed(extra_job["review_paths"]))
                manifest_rows.append(extra_job)
                manifest_path.write_text(
                    "".join(json.dumps(row) + "\n" for row in manifest_rows),
                    encoding="utf-8",
                )
                usage_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                summary["call_count"] = cast(int, summary["call_count"]) + 1
                summary["executed_call_count"] = cast(int, summary["executed_call_count"]) + 1
                summary["elapsed_seconds_total"] = cast(float, summary["elapsed_seconds_total"]) + 1.0
                totals = dict(cast(dict[str, int], summary["token_usage_totals"]))
                totals["input_tokens"] += 10
                totals["output_tokens"] += 2
                summary["token_usage_totals"] = totals

                with self.assertRaisesRegex(AuditCapsuleError, "identity"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp), selected_count=2)
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
            source_usage = next(row for row in rows if row["kind"] == "source_dossier")
            extra_usage = {**source_usage, "job_id": f"{source_usage['job_id']}-extra"}
            rows.append(extra_usage)
            manifest_path = fixture.root / source_usage["manifest_path"]
            manifest_rows = [json.loads(line) for line in manifest_path.read_text(encoding="utf-8").splitlines()]
            source_job = next(row for row in manifest_rows if row["job_id"] == source_usage["job_id"])
            manifest_rows.append({**source_job, "job_id": extra_usage["job_id"]})
            manifest_path.write_text(
                "".join(json.dumps(row) + "\n" for row in manifest_rows),
                encoding="utf-8",
            )
            usage_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            summary["call_count"] = cast(int, summary["call_count"]) + 1
            summary["executed_call_count"] = cast(int, summary["executed_call_count"]) + 1
            summary["elapsed_seconds_total"] = cast(float, summary["elapsed_seconds_total"]) + 1.0
            totals = dict(cast(dict[str, int], summary["token_usage_totals"]))
            totals["input_tokens"] += 10
            totals["output_tokens"] += 2
            summary["token_usage_totals"] = totals

            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            extra_receipt = next(job for job in receipt["jobs"] if job["job_id"] == extra_usage["job_id"])
            self.assertEqual(extra_receipt["identity_scope"], "episode")
            self.assertEqual(extra_receipt["episode_id"], "episode-2026-07-10-01-frontier-ml-roundup")
            self.assertEqual(extra_receipt["paper_ids"], fixture.reviewed_ids)
            episode_path = fixture.episode.relative_to(fixture.root).as_posix()
            self.assertEqual(
                extra_receipt["review_paths"],
                [f"{episode_path}/audit/reviews/{paper_id}.json" for paper_id in fixture.reviewed_ids],
            )
            shutil.rmtree(fixture.root / "agent_jobs" / "manifests")
            self.assertEqual(validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)), [])

            extra_receipt["paper_ids"] = list(reversed(extra_receipt["paper_ids"]))
            paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("identity" in error for error in errors), errors)

    def test_non_episode_job_contract_is_explicitly_operational(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            output_path = fixture.root / "data" / "candidates" / "operational.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text("{}\n", encoding="utf-8")
            operational = fixture._usage_row(
                "candidate-shortlist-2026-07-10-operational",
                "candidate_shortlist",
                output_path.relative_to(fixture.root).as_posix(),
            )
            with usage_path.open("a", encoding="utf-8") as usage_file:
                usage_file.write(json.dumps(operational) + "\n")
            manifest_path = fixture.root / str(operational["manifest_path"])
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(
                json.dumps(
                    {
                        "job_id": operational["job_id"],
                        "kind": operational["kind"],
                        "input_paths": [fixture.episode.relative_to(fixture.root).joinpath("manifest.json").as_posix()],
                        "output_path": operational["output_path"],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            summary["call_count"] = cast(int, summary["call_count"]) + 1
            summary["executed_call_count"] = cast(int, summary["executed_call_count"]) + 1
            summary["elapsed_seconds_total"] = cast(float, summary["elapsed_seconds_total"]) + 1.0
            totals = dict(cast(dict[str, int], summary["token_usage_totals"]))
            totals["input_tokens"] += 10
            totals["output_tokens"] += 2
            summary["token_usage_totals"] = totals

            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            receipt_job = next(job for job in receipt["jobs"] if job["job_id"] == operational["job_id"])
            self.assertEqual(receipt_job["identity_scope"], "operational")
            self.assertNotIn("episode_id", receipt_job)
            shutil.rmtree(fixture.root / "agent_jobs" / "manifests")
            self.assertEqual(validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)), [])

    def test_operational_jobs_forbid_episode_identity_and_require_kind_specific_ids(self) -> None:
        cases = (
            ("candidate_shortlist", "candidate-shortlist-2026-07-10-frontier", "episode_id"),
            (
                "applied_candidate_assessment",
                "applied-assessment-2026-07-10-applied-lane-0001",
                "episode_id",
            ),
            (
                "applied_candidate_shortlist",
                "applied-candidate-shortlist-2026-07-10-applied",
                "review_paths",
            ),
        )

        def prepare(
            root: Path,
            kind: str,
            job_id: str,
            *,
            manifest_identity_field: str | None = None,
        ) -> tuple[
            AuditCapsuleFixture,
            audit_module.AuditCapsulePaths,
            dict[str, object],
            Path,
            dict[str, object],
        ]:
            fixture = AuditCapsuleFixture(root)
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            output_path = fixture.root / "data" / "triage" / f"{kind}.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text("{}\n", encoding="utf-8")
            operational = fixture._usage_row(
                job_id,
                kind,
                output_path.relative_to(fixture.root).as_posix(),
            )
            with usage_path.open("a", encoding="utf-8") as usage_file:
                usage_file.write(json.dumps(operational) + "\n")
            manifest_path = fixture.root / str(operational["manifest_path"])
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_row: dict[str, object] = {
                "job_id": operational["job_id"],
                "kind": operational["kind"],
                "input_paths": [fixture.episode.relative_to(fixture.root).joinpath("manifest.json").as_posix()],
                "output_path": operational["output_path"],
            }
            if manifest_identity_field is not None:
                manifest_row[manifest_identity_field] = ["fake"] if manifest_identity_field.endswith("s") else "fake"
            manifest_path.write_text(json.dumps(manifest_row) + "\n", encoding="utf-8")
            summary["call_count"] = cast(int, summary["call_count"]) + 1
            summary["executed_call_count"] = cast(int, summary["executed_call_count"]) + 1
            summary["elapsed_seconds_total"] = cast(float, summary["elapsed_seconds_total"]) + 1.0
            totals = dict(cast(dict[str, int], summary["token_usage_totals"]))
            totals["input_tokens"] += 10
            totals["output_tokens"] += 2
            summary["token_usage_totals"] = totals
            return fixture, paths, summary, usage_path, operational

        for kind, job_id, identity_field in cases:
            with self.subTest(kind=kind, phase="manifest"), tempfile.TemporaryDirectory() as tmp:
                fixture, _, summary, usage_path, _ = prepare(
                    Path(tmp),
                    kind,
                    job_id,
                    manifest_identity_field=identity_field,
                )
                with self.assertRaisesRegex(AuditCapsuleError, "operational.*identity"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

            with self.subTest(kind=kind, phase="historical"), tempfile.TemporaryDirectory() as tmp:
                fixture, paths, summary, usage_path, operational = prepare(Path(tmp), kind, job_id)
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
                receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
                receipt_job = next(job for job in receipt["jobs"] if job["job_id"] == operational["job_id"])
                self.assertEqual(receipt_job["identity_scope"], "operational")
                self.assertTrue(
                    {"episode_id", "paper_id", "paper_ids", "review_paths"}.isdisjoint(receipt_job)
                )
                shutil.rmtree(fixture.root / "agent_jobs" / "manifests")
                receipt_job[identity_field] = ["fake"] if identity_field.endswith("s") else "fake"
                paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")
                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertTrue(any("operational" in error and "identity" in error for error in errors), errors)

        with tempfile.TemporaryDirectory() as tmp:
            fixture, paths, summary, usage_path, operational = prepare(
                Path(tmp),
                "applied_candidate_assessment",
                "applied-assessment-2026-07-10-applied-lane-0001",
                manifest_identity_field="paper_ids",
            )
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            receipt_job = next(job for job in receipt["jobs"] if job["job_id"] == operational["job_id"])
            self.assertEqual(receipt_job["identity_scope"], "operational")
            self.assertNotIn("paper_ids", receipt_job)

        with tempfile.TemporaryDirectory() as tmp:
            fixture, _, summary, usage_path, _ = prepare(
                Path(tmp),
                "candidate_shortlist",
                "episode-2026-07-10-01-frontier-ml-roundup-dossier-extra",
            )
            with self.assertRaisesRegex(AuditCapsuleError, "candidate_shortlist.*job_id"):
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )

    def test_usage_rows_are_bound_to_unique_manifest_jobs(self) -> None:
        cases = ("kind", "output", "duplicate-manifest", "duplicate-usage")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
                dossier_row = next(row for row in rows if row["kind"] == "source_dossier")
                if case == "kind":
                    dossier_row["kind"] = "research_ideas"
                elif case == "output":
                    dossier_row["output_path"] = fixture.episode.joinpath("research_ideas.json").as_posix()
                elif case == "duplicate-manifest":
                    manifest_path = fixture.root / dossier_row["manifest_path"]
                    manifest_rows = manifest_path.read_text(encoding="utf-8").splitlines()
                    manifest_path.write_text("\n".join([*manifest_rows, manifest_rows[0]]) + "\n", encoding="utf-8")
                else:
                    rows.append(dict(dossier_row))
                    summary["call_count"] = len(rows)
                    summary["executed_call_count"] = cast(int, summary["executed_call_count"]) + 1
                    summary["elapsed_seconds_total"] = cast(float, summary["elapsed_seconds_total"]) + 1.0
                    totals = dict(cast(dict[str, int], summary["token_usage_totals"]))
                    totals["input_tokens"] += 10
                    totals["output_tokens"] += 2
                    summary["token_usage_totals"] = totals
                usage_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

                with self.assertRaisesRegex(AuditCapsuleError, "duplicate|kind|output"):
                    finalize_audit_capsule(
                        fixture.root,
                        fixture.episode.relative_to(fixture.root),
                        summary,
                        usage_path,
                        "codex",
                    )

    def test_referenced_job_manifest_rejects_duplicate_unrelated_job_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            rows = [json.loads(line) for line in usage_path.read_text(encoding="utf-8").splitlines()]
            dossier_row = next(row for row in rows if row["kind"] == "source_dossier")
            manifest_path = fixture.root / dossier_row["manifest_path"]
            unrelated = {
                "job_id": "unrelated-job",
                "kind": "source_dossier",
                "input_paths": [fixture.episode.relative_to(fixture.root).joinpath("manifest.json").as_posix()],
                "output_path": fixture.episode.relative_to(fixture.root).joinpath("script.json").as_posix(),
            }
            with manifest_path.open("a", encoding="utf-8") as manifest_file:
                manifest_file.write(json.dumps(unrelated) + "\n")
                manifest_file.write(json.dumps(unrelated) + "\n")

            with self.assertRaisesRegex(AuditCapsuleError, "duplicate job_id 'unrelated-job'"):
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )

    def test_review_output_digest_links_runtime_review_to_durable_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            review_job = next(job for job in receipt["jobs"] if job["kind"] == "review")
            link = review_job["review_output_link"]
            self.assertEqual(link["runtime_path"], f"data/reviews/{fixture.reviewed_ids[0]}.json")
            self.assertEqual(link["durable_path"], f"audit/reviews/{fixture.reviewed_ids[0]}.json")
            self.assertEqual(link["sha256"], receipt["artifact_sha256"][link["durable_path"]])

            runtime_review = fixture.root / link["runtime_path"]
            runtime_review.write_bytes(runtime_review.read_bytes() + b"\n")
            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )
            durable_review = fixture.episode / link["durable_path"]
            durable_review.write_bytes(durable_review.read_bytes() + b"\n")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(
                any(f"audit/reviews/{fixture.reviewed_ids[0]}.json" in error and "digest" in error for error in errors)
            )

    def test_selection_output_links_runtime_selection_to_durable_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            fixture.selection_path.write_bytes(fixture.selection_path.read_bytes() + b"\n")

            with self.assertRaisesRegex(AuditCapsuleError, "selection output raw bytes"):
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            drifted = fixture.selection()
            selected = cast(list[dict[str, object]], drifted["selected_papers"])
            rejected = cast(list[dict[str, object]], drifted["rejected_papers"])
            selected[0]["paper_id"] = fixture.reviewed_ids[1]
            rejected[0]["paper_id"] = fixture.reviewed_ids[0]
            fixture.write_selection(drifted)

            with self.assertRaisesRegex(AuditCapsuleError, "selection output.*durable audit selection"):
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            selection_job = next(job for job in receipt["jobs"] if job["kind"] == "episode_selection")
            link = selection_job["selection_output_link"]
            self.assertEqual(link["runtime_path"], fixture.selection_path.relative_to(fixture.root).as_posix())
            self.assertEqual(link["durable_path"], "audit/episode_selection.json")
            self.assertRegex(link["canonical_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(link["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(link["sha256"], receipt["artifact_sha256"][link["durable_path"]])
            self.assertEqual(
                link["sha256"],
                selection_job["output_sha256"][link["runtime_path"]],
            )

            runtime_selection_bytes = fixture.selection_path.read_bytes()
            durable_selection_bytes = paths.selection.read_bytes()
            fixture.selection_path.write_bytes(runtime_selection_bytes + b"\n")
            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )
            fixture.selection_path.write_bytes(runtime_selection_bytes)
            paths.selection.write_bytes(durable_selection_bytes + b" ")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(
                any("selection output" in error and "raw digest linkage" in error for error in errors),
                errors,
            )
            paths.selection.write_bytes(durable_selection_bytes)

            original_read = audit_module._read_regular_bytes

            def fail_selection_digest_read(root: Path, path: Path, label: str) -> bytes:
                if path in {paths.selection, fixture.selection_path} and (
                    label.startswith("run receipt artifact") or ".output_sha256[" in label
                ):
                    raise OSError("probe selection digest failure")
                return original_read(root, path, label)

            with patch.object(
                audit_module,
                "_read_regular_bytes",
                side_effect=fail_selection_digest_read,
            ):
                errors = validate_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                )
            self.assertTrue(
                any("probe selection digest failure" in error for error in errors),
                errors,
            )

            fixture.selection_path.unlink()
            self.assertEqual(
                validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)),
                [],
            )
            receipt["jobs"][receipt["jobs"].index(selection_job)]["selection_output_link"][
                "canonical_sha256"
            ] = "0" * 64
            paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("selection output" in error and "linkage" in error for error in errors), errors)

    def test_historical_receipt_usage_aggregates_and_log_digest_are_self_consistent(self) -> None:
        mutations = ("call_count", "tokens", "elapsed", "malformed-log-digest", "duplicate-job")
        for mutation in mutations:
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
                receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
                if mutation == "call_count":
                    receipt["usage"]["call_count"] += 1
                elif mutation == "tokens":
                    receipt["usage"]["token_usage_totals"]["input_tokens"] += 1
                elif mutation == "elapsed":
                    receipt["usage"]["elapsed_seconds_total"] += 1.0
                elif mutation == "malformed-log-digest":
                    receipt["usage_log_sha256"] = "not-a-digest"
                else:
                    receipt["jobs"].append(dict(receipt["jobs"][0]))
                paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")
                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertTrue(any("usage" in error or "duplicate job" in error for error in errors))

    def test_dossier_only_completion_profile_omits_post_dossier_outputs_and_jobs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream(dossier_only=True)
            summary, usage_path = fixture.usage(dossier_only=True)

            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
                dossier_only=True,
            )

            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            self.assertEqual(receipt["completion_profile"], "dossier_only")
            self.assertFalse(any(job["kind"] in {"research_ideas", "promote_memory"} for job in receipt["jobs"]))
            self.assertEqual(validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root)), [])

            forbidden_job = dict(receipt["jobs"][-1])
            forbidden_job["kind"] = "research_ideas"
            receipt["jobs"].append(forbidden_job)
            paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("dossier_only profile forbids" in error for error in errors))

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            (fixture.episode / "research_ideas.json").unlink()
            summary, usage_path = fixture.usage()
            with self.assertRaisesRegex(AuditCapsuleError, "research_ideas.json"):
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
            self.assertFalse(paths.run_receipt.exists())

    def test_validation_returns_required_paths_first_and_actionable_digest_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(errors)
            self.assertIn("audit/candidate_universe.json is missing", errors[0])

        with tempfile.TemporaryDirectory() as tmp:
            fixture = AuditCapsuleFixture(Path(tmp))
            paths = fixture.stage()
            fixture.write_downstream()
            summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                fixture.root,
                fixture.episode.relative_to(fixture.root),
                summary,
                usage_path,
                "codex",
            )
            receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
            receipt["artifact_sha256"]["audit/reviewed_papers.json"] = "not-a-digest"
            receipt["artifact_sha256"]["audit/run_receipt.json"] = "e" * 64
            paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")
            errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
            self.assertTrue(any("malformed SHA256" in error for error in errors))
            self.assertTrue(any("must not digest itself" in error for error in errors))

    def test_historical_validation_is_total_for_corrupt_types_and_filesystem_nodes(self) -> None:
        receipt_mutations = (
            ("full-status-list", False, lambda receipt: receipt["jobs"][0].__setitem__("status", [])),
            ("dossier-status-list", True, lambda receipt: receipt["jobs"][0].__setitem__("status", [])),
            ("full-kind-list", False, lambda receipt: receipt["jobs"][0].__setitem__("kind", [])),
            ("dossier-kind-list", True, lambda receipt: receipt["jobs"][0].__setitem__("kind", [])),
            ("input-digest-list", False, lambda receipt: receipt["jobs"][0].__setitem__("input_sha256", [])),
            (
                "non-durable-map",
                False,
                lambda receipt: receipt["jobs"][0].__setitem__("non_durable_output_paths", {}),
            ),
            ("artifact-list", False, lambda receipt: receipt.__setitem__("artifact_sha256", [])),
            ("usage-list", False, lambda receipt: receipt.__setitem__("usage", [])),
        )
        for name, dossier_only, mutate in receipt_mutations:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                paths = fixture.stage()
                fixture.write_downstream(dossier_only=dossier_only)
                summary, usage_path = fixture.usage(dossier_only=dossier_only)
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                    dossier_only=dossier_only,
                )
                receipt = json.loads(paths.run_receipt.read_text(encoding="utf-8"))
                mutate(receipt)
                paths.run_receipt.write_text(json.dumps(receipt), encoding="utf-8")

                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertIsInstance(errors, list)
                self.assertTrue(errors)

        optional_mutations = (
            ("durable-directory", "memory_card_selection.json", True),
            ("transient-directory", "script.json", False),
            ("transient-malformed-json", "script.json", False),
        )
        for mutation, relative, should_error in optional_mutations:
            with self.subTest(optional=mutation), tempfile.TemporaryDirectory() as tmp:
                fixture = AuditCapsuleFixture(Path(tmp))
                fixture.stage()
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                finalize_audit_capsule(
                    fixture.root,
                    fixture.episode.relative_to(fixture.root),
                    summary,
                    usage_path,
                    "codex",
                )
                optional = fixture.episode / relative
                optional.unlink()
                if mutation.endswith("directory"):
                    optional.mkdir()
                else:
                    optional.write_text("{malformed", encoding="utf-8")

                errors = validate_audit_capsule(fixture.root, fixture.episode.relative_to(fixture.root))
                self.assertIsInstance(errors, list)
                if should_error:
                    self.assertTrue(any(relative in error for error in errors), errors)
                else:
                    self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
