import json
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from paper_radio.agents.codex_home import run_codex_command
from paper_radio.agents.contracts import job_contract
from paper_radio.agents.jobs import find_job
from paper_radio.agents.review_workspace import isolated_review_workspace
from paper_radio.agents.usage import active_agent_usage
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.core.io import write_json
from paper_radio.core.paths import resolve_project_path
from paper_radio.discovery.source_fetch import validate_review_job_sources
from paper_radio.episodes.angles import episode_angle_path
from paper_radio.episodes.notebooklm_handoff import handoff_path_for_bundle
from paper_radio.episodes.research_ideas import (
    research_ideas_markdown_path_for_job,
    write_research_ideas_generated_artifacts,
)
from paper_radio.episodes.source_outputs import (
    apply_source_dossier_completion_side_effects,
    write_source_dossier_generated_artifacts,
)
from paper_radio.memory.cards import apply_memory_update_file
from paper_radio.prompts import build_job_prompt
from paper_radio.validation.outputs import (
    GeneratedArtifactDriftError,
    OutputValidationError,
    validate_job_output,
    validate_source_dossier_record,
)


def check_agent_available(agent: str) -> None:
    if agent == "codex":
        command = ["codex", "--version"]
    elif agent == "claude":
        command = ["claude", "--version"]
    else:
        raise ValueError("agent must be 'codex' or 'claude'")

    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or f"exit code {result.returncode}").strip()
        raise RuntimeError(f"{agent} CLI is not usable: {detail}")


def build_codex_command(job: Mapping[str, object], prompt: str) -> list[str]:
    contract = job_contract(job["kind"])
    command = [
        "codex",
        "exec",
        "--ephemeral",
        "--ignore-user-config",
        "--json",
    ]
    if job.get("kind") == "review":
        command.append("--skip-git-repo-check")
    if contract.codex_model:
        command.extend(["--model", contract.codex_model])
    if contract.codex_reasoning_effort:
        command.extend(["-c", f'model_reasoning_effort="{contract.codex_reasoning_effort}"'])
    command.extend(
        [
            "--sandbox",
            "workspace-write",
            "--output-schema",
            contract.schema_path,
            "-o",
            str(job["output_path"]),
            prompt,
        ]
    )
    return command


def build_claude_command(job: Mapping[str, object], prompt: str, root: Path = PROJECT_ROOT) -> list[str]:
    contract = job_contract(job["kind"])
    schema = json.dumps(contract.schema, ensure_ascii=False)
    return [
        "claude",
        "-p",
        prompt,
        "--output-format",
        "json",
        "--json-schema",
        schema,
    ]


_WRITTEN_SCHEMAS: set[Path] = set()


def _write_schema_for_job(job: Mapping[str, object], root: Path) -> None:
    contract = job_contract(job["kind"])
    schema_path = resolve_project_path(root, contract.schema_path)
    if schema_path in _WRITTEN_SCHEMAS:
        return
    write_json(schema_path, contract.schema, sort_keys=True)
    _WRITTEN_SCHEMAS.add(schema_path)


def _normalize_source_dossier_output(job: Mapping[str, object], output: Any) -> Any:
    if job.get("kind") != "source_dossier" or not isinstance(output, dict):
        return output
    normalized = dict(output)
    existing_citations = normalized.get("citations", [])
    if not isinstance(existing_citations, list):
        existing_citations = []
    citations = [str(citation) for citation in existing_citations if str(citation)]
    review_paths = job.get("review_paths", [])
    if not isinstance(review_paths, list | tuple):
        review_paths = []
    for review_path in review_paths:
        review_path_text = str(review_path)
        if review_path_text not in citations:
            citations.append(review_path_text)
    normalized["citations"] = citations
    return normalized


def _normalize_research_ideas_output(job: Mapping[str, object], output: Any) -> Any:
    if job.get("kind") != "research_ideas" or not isinstance(output, dict):
        return output
    normalized = dict(output)
    for field in ("episode_id", "title", "episode_type"):
        value = job.get(field)
        if value is not None:
            normalized[field] = str(value)

    existing_citations = normalized.get("citations", [])
    if not isinstance(existing_citations, list):
        existing_citations = []
    citations = [str(citation) for citation in existing_citations if str(citation)]
    required_citations: list[object] = []
    bundle_output_path = job.get("bundle_output_path")
    if bundle_output_path:
        required_citations.append(bundle_output_path)
    review_paths = job.get("review_paths", [])
    if isinstance(review_paths, list | tuple):
        required_citations.extend(review_paths)
    for required_citation in required_citations:
        citation_text = str(required_citation)
        if citation_text not in citations:
            citations.append(citation_text)
    normalized["citations"] = citations
    return normalized


def _normalize_memory_card_selection_output(job: Mapping[str, object], output: Any) -> Any:
    if job.get("kind") != "memory_card_selection" or not isinstance(output, dict):
        return output
    normalized = dict(output)
    for field in ("episode_id", "title", "episode_type"):
        value = job.get(field)
        if value is not None:
            normalized[field] = str(value)
    existing_citations = normalized.get("citations", [])
    if not isinstance(existing_citations, list):
        existing_citations = []
    citations = [str(citation) for citation in existing_citations if str(citation)]
    review_paths = job.get("review_paths", [])
    if isinstance(review_paths, list | tuple):
        for review_path in review_paths:
            review_path_text = str(review_path)
            if review_path_text not in citations:
                citations.append(review_path_text)
    selected_cards = normalized.get("selected_cards", [])
    if isinstance(selected_cards, list):
        for selected in selected_cards:
            if isinstance(selected, Mapping):
                card_path = str(selected.get("card_path", ""))
                if card_path and card_path not in citations:
                    citations.append(card_path)
    normalized["citations"] = citations
    return normalized


def _normalize_job_output(job: Mapping[str, object], output: Any) -> Any:
    output = _normalize_source_dossier_output(job, output)
    output = _normalize_research_ideas_output(job, output)
    return _normalize_memory_card_selection_output(job, output)


def _extract_claude_output(stdout: str) -> Any:
    payload: Any = json.loads(stdout)
    if isinstance(payload, dict) and "structured_output" in payload:
        output = payload["structured_output"]
    elif isinstance(payload, dict) and "result" in payload:
        output = payload["result"]
    else:
        output = payload
    if isinstance(output, str):
        stripped = output.strip()
        if stripped:
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                return output
            if isinstance(parsed, dict | list):
                return parsed
    return output


def _write_structured_output(job: Mapping[str, object], output: Any, root: Path) -> None:
    output = _normalize_job_output(job, output)
    output_path = resolve_project_path(root, job["output_path"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(output, str):
        output_path.write_text(output, encoding="utf-8")
    else:
        output_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if isinstance(output, Mapping):
        write_source_dossier_generated_artifacts(root, job, output)
        write_research_ideas_generated_artifacts(root, job, output)


def _write_codex_sidecar_outputs(job: Mapping[str, object], root: Path) -> None:
    output_path = resolve_project_path(root, job["output_path"])
    if not output_path.exists():
        return
    try:
        output = json.loads(output_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return
    output = _normalize_job_output(job, output)
    output_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if isinstance(output, Mapping):
        write_source_dossier_generated_artifacts(root, job, output)
        write_research_ideas_generated_artifacts(root, job, output)


def _remove_invalid_outputs(job: Mapping[str, object], root: Path) -> None:
    paths = [job.get("output_path")]
    if job.get("kind") == "source_dossier":
        paths.append(job.get("bundle_output_path"))
        bundle_output_path = job.get("bundle_output_path")
        if bundle_output_path:
            paths.append(handoff_path_for_bundle(resolve_project_path(root, bundle_output_path)))
        paths.append(episode_angle_path(root, job))
    elif job.get("kind") == "research_ideas":
        paths.append(research_ideas_markdown_path_for_job(root, job))
    for path in paths:
        if not path:
            continue
        output_path = resolve_project_path(root, path)
        if output_path.exists():
            output_path.unlink()


def _validate_written_job_output(job: Mapping[str, object], root: Path) -> None:
    try:
        validate_job_output(root, job)
    except GeneratedArtifactDriftError:
        raise
    except OutputValidationError:
        _remove_invalid_outputs(job, root)
        raise


def _apply_valid_job_side_effects(job: Mapping[str, object], root: Path) -> None:
    kind = str(job.get("kind", ""))
    if kind == "source_dossier":
        output_path = resolve_project_path(root, job["output_path"])
        output = json.loads(output_path.read_text(encoding="utf-8"))
        if isinstance(output, Mapping):
            apply_source_dossier_completion_side_effects(root, job, output)
    elif kind == "promote_memory":
        apply_memory_update_file(root, job)


def _captured_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _record_agent_attempt(
    *,
    job: Mapping[str, object],
    manifest_path: Path,
    agent: str,
    model: str | None,
    stdout: object,
    stderr: object,
    returncode: int,
    elapsed_seconds: float,
) -> None:
    recorder = active_agent_usage()
    if recorder is None:
        return
    recorder.record_executed_job(
        job=job,
        manifest_path=manifest_path,
        agent=agent,
        model=model,
        stdout=_captured_text(stdout),
        stderr=_captured_text(stderr),
        returncode=returncode,
        elapsed_seconds=elapsed_seconds,
    )


def _run_codex_and_record(
    *,
    job: Mapping[str, object],
    manifest_path: Path,
    command: list[str],
    cwd: Path,
) -> subprocess.CompletedProcess[Any]:
    started = time.perf_counter()
    try:
        result = run_codex_command(
            command,
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
        )
    except subprocess.CalledProcessError as error:
        _record_agent_attempt(
            job=job,
            manifest_path=manifest_path,
            agent="codex",
            model=job_contract(job["kind"]).codex_model,
            stdout=error.stdout,
            stderr=error.stderr,
            returncode=error.returncode,
            elapsed_seconds=time.perf_counter() - started,
        )
        raise
    _record_agent_attempt(
        job=job,
        manifest_path=manifest_path,
        agent="codex",
        model=job_contract(job["kind"]).codex_model,
        stdout=result.stdout,
        stderr=result.stderr,
        returncode=result.returncode,
        elapsed_seconds=time.perf_counter() - started,
    )
    result.check_returncode()
    return result


def _run_claude_and_record(
    *,
    job: Mapping[str, object],
    manifest_path: Path,
    command: list[str],
    cwd: Path,
) -> subprocess.CompletedProcess[Any]:
    started = time.perf_counter()
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
        )
    except subprocess.CalledProcessError as error:
        _record_agent_attempt(
            job=job,
            manifest_path=manifest_path,
            agent="claude",
            model=None,
            stdout=error.stdout,
            stderr=error.stderr,
            returncode=error.returncode,
            elapsed_seconds=time.perf_counter() - started,
        )
        raise
    _record_agent_attempt(
        job=job,
        manifest_path=manifest_path,
        agent="claude",
        model=None,
        stdout=result.stdout,
        stderr=result.stderr,
        returncode=result.returncode,
        elapsed_seconds=time.perf_counter() - started,
    )
    result.check_returncode()
    return result


def _run_isolated_review_job(
    job: Mapping[str, object],
    manifest_path: Path,
    agent: str,
    command: list[str],
    root: Path,
) -> None:
    with isolated_review_workspace(root, job) as workspace:
        if agent == "codex":
            _run_codex_and_record(
                job=job,
                manifest_path=manifest_path,
                command=command,
                cwd=workspace.root,
            )
            _write_codex_sidecar_outputs(job, workspace.root)
        else:
            result = _run_claude_and_record(
                job=job,
                manifest_path=manifest_path,
                command=command,
                cwd=workspace.root,
            )
            output = _extract_claude_output(result.stdout)
            output = _normalize_job_output(job, output)
            _write_structured_output(job, output, workspace.root)
        _validate_written_job_output(job, workspace.root)
        workspace.publish()


def _validate_review_output_path(job: Mapping[str, object]) -> None:
    if job.get("kind") != "review":
        return
    paper_id = str(job.get("paper_id", ""))
    expected_output_path = f"data/reviews/{paper_id}.json"
    if job.get("output_path") != expected_output_path:
        raise ValueError(
            f"review output_path must exactly equal {expected_output_path!r}, got {job.get('output_path')!r}"
        )


def run_job(
    manifest_path: Path,
    job_id: str,
    agent: str,
    root: Path = PROJECT_ROOT,
    dry_run: bool = False,
) -> list[str]:
    job = find_job(manifest_path, job_id)
    validate_review_job_sources(root, job)
    _validate_review_output_path(job)
    if not dry_run:
        _write_schema_for_job(job, root)
        check_agent_available(agent)
    prompt = build_job_prompt(job, root=root)
    if agent == "codex":
        command = build_codex_command(job, prompt)
    elif agent == "claude":
        command = build_claude_command(job, prompt, root)
    else:
        raise ValueError("agent must be 'codex' or 'claude'")

    if dry_run:
        return command

    if job.get("kind") == "review":
        _run_isolated_review_job(job, manifest_path, agent, command, root)
        return command

    resolve_project_path(root, job["output_path"]).parent.mkdir(parents=True, exist_ok=True)

    if agent == "codex":
        _run_codex_and_record(
            job=job,
            manifest_path=manifest_path,
            command=command,
            cwd=root,
        )
        _write_codex_sidecar_outputs(job, root)
        _validate_written_job_output(job, root)
        _apply_valid_job_side_effects(job, root)
    else:
        result = _run_claude_and_record(
            job=job,
            manifest_path=manifest_path,
            command=command,
            cwd=root,
        )
        output = _extract_claude_output(result.stdout)
        output = _normalize_job_output(job, output)
        if job.get("kind") == "source_dossier" and isinstance(output, Mapping):
            validate_source_dossier_record(job, output, root=root)
        _write_structured_output(job, output, root)
        _validate_written_job_output(job, root)
        _apply_valid_job_side_effects(job, root)
    return command
