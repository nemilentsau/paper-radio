import json
import os
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from paper_radio.agents.contracts import JOB_CONTRACTS, schema_for_kind, schema_path_for_kind
from paper_radio.agents.jobs import write_agent_job_artifacts
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.prompts import build_job_prompt, build_research_ideas_prompt, build_source_dossier_prompt


class AgentJobsTest(unittest.TestCase):
    def _schema(self, schema_path: str) -> dict[str, Any]:
        return json.loads((PROJECT_ROOT / schema_path).read_text(encoding="utf-8"))

    def test_contract_registry_maps_kinds_to_schema_paths_and_objects(self):
        self.assertEqual(
            schema_path_for_kind("applied_candidate_assessment"),
            "agent_jobs/schemas/applied-candidate-assessment.schema.json",
        )
        self.assertEqual(
            schema_path_for_kind("applied_candidate_shortlist"),
            "agent_jobs/schemas/applied-candidate-shortlist.schema.json",
        )
        self.assertEqual(
            schema_path_for_kind("candidate_shortlist"),
            "agent_jobs/schemas/candidate-shortlist.schema.json",
        )
        self.assertEqual(schema_path_for_kind("episode_selection"), "agent_jobs/schemas/episode-selection.schema.json")
        self.assertEqual(schema_path_for_kind("review"), "agent_jobs/schemas/review-record.schema.json")
        self.assertEqual(
            schema_path_for_kind("memory_card_selection"),
            "agent_jobs/schemas/memory-card-selection.schema.json",
        )
        self.assertIn("episode_angle", schema_for_kind("source_dossier")["required"])
        self.assertIn("research_dossier_markdown", schema_for_kind("source_dossier")["required"])
        self.assertIn("ideas", schema_for_kind("research_ideas")["required"])
        self.assertEqual(schema_for_kind("source_dossier"), self._schema(schema_path_for_kind("source_dossier")))

    def test_codex_contracts_pin_full_model_and_reasoning_levels(self):
        contracts = {contract.kind: contract for contract in JOB_CONTRACTS}

        for contract in contracts.values():
            model = str(contract.codex_model)
            self.assertEqual(model, "gpt-5.6-sol")
            self.assertNotIn("mini", model)

        self.assertEqual(contracts["applied_candidate_assessment"].codex_reasoning_effort, "high")
        self.assertEqual(contracts["applied_candidate_shortlist"].codex_reasoning_effort, "high")
        self.assertEqual(contracts["candidate_shortlist"].codex_reasoning_effort, "high")
        self.assertEqual(contracts["episode_selection"].codex_reasoning_effort, "high")
        self.assertEqual(contracts["review"].codex_reasoning_effort, "high")
        self.assertEqual(contracts["source_dossier"].codex_reasoning_effort, "high")
        self.assertEqual(contracts["memory_card_selection"].codex_reasoning_effort, "high")
        self.assertEqual(contracts["research_ideas"].codex_reasoning_effort, "xhigh")
        self.assertEqual(contracts["promote_memory"].codex_reasoning_effort, "high")
        self.assertFalse(hasattr(contracts["review"], "codex_ignore_user_config"))

    def test_schemas_define_standalone_paper_radio_records(self):
        assessment_schema = self._schema(schema_path_for_kind("applied_candidate_assessment"))
        applied_shortlist_schema = self._schema(schema_path_for_kind("applied_candidate_shortlist"))
        shortlist_schema = self._schema(schema_path_for_kind("candidate_shortlist"))
        selection_schema = self._schema(schema_path_for_kind("episode_selection"))
        review_schema = self._schema(schema_path_for_kind("review"))
        source_schema = self._schema(schema_path_for_kind("source_dossier"))
        memory_selection_schema = self._schema(schema_path_for_kind("memory_card_selection"))
        research_schema = self._schema(schema_path_for_kind("research_ideas"))
        memory_schema = self._schema(schema_path_for_kind("promote_memory"))

        assessment_items = assessment_schema["properties"]["assessments"]["items"]["properties"]
        self.assertEqual(assessment_schema["properties"]["assessments"]["maxItems"], 40)
        self.assertEqual(
            assessment_items["ai_role"]["enum"],
            ["central", "supporting", "incidental", "none", "unclear"],
        )
        self.assertEqual(assessment_items["outcome"]["enum"], ["advance", "hold", "drop"])
        self.assertEqual(applied_shortlist_schema["properties"]["selected_papers"]["maxItems"], 10)
        diversity_exception = applied_shortlist_schema["properties"]["diversity_exception"]
        self.assertEqual(
            diversity_exception["required"],
            [
                "used",
                "omitted_advance_lanes",
                "stronger_selected_paper_ids",
                "rationale",
            ],
        )
        self.assertFalse(diversity_exception["additionalProperties"])
        self.assertEqual(diversity_exception["properties"]["used"], {"type": "boolean"})
        self.assertIn("diversity_exception", applied_shortlist_schema["required"])
        self.assertIn("selected_papers", shortlist_schema["required"])
        self.assertEqual(shortlist_schema["properties"]["selected_papers"]["maxItems"], 10)
        self.assertEqual(
            shortlist_schema["properties"]["selection_mode"]["enum"],
            ["independent", "extends_prior_angle", "contrasts_prior_angle", "hybrid"],
        )
        self.assertIn("selected_papers", selection_schema["required"])
        self.assertIn("rejected_papers", selection_schema["required"])
        self.assertEqual(selection_schema["properties"]["selected_papers"]["maxItems"], 10)
        self.assertIn("research_score", review_schema["properties"])
        self.assertIn("podcast_score", review_schema["properties"])
        self.assertIn("episode_angle", source_schema["required"])
        self.assertIn("research_dossier_markdown", source_schema["required"])
        self.assertIn("recommended_upload_sources", source_schema["required"])
        self.assertEqual(
            source_schema["properties"]["episode_angle"]["properties"]["angle_reuse_decision"]["enum"],
            ["reuse", "extend", "rotate", "hybrid"],
        )
        self.assertNotIn("minLength", source_schema["properties"]["episode_angle"]["properties"]["lead_angle"])
        self.assertNotIn("minLength", source_schema["properties"]["episode_angle"]["properties"]["brief_summary"])
        self.assertNotIn("minLength", source_schema["properties"]["episode_angle"]["properties"]["selection_rationale"])
        self.assertEqual(source_schema["properties"]["episode_angle"]["properties"]["supporting_papers"]["minItems"], 1)
        self.assertEqual(
            source_schema["properties"]["episode_angle"]["properties"]["what_to_vary_next_time"]["minItems"],
            1,
        )
        self.assertEqual(source_schema["properties"]["recommended_upload_sources"]["maxItems"], 2)
        self.assertIn("selected_cards", memory_selection_schema["required"])
        self.assertEqual(memory_selection_schema["properties"]["selected_cards"]["maxItems"], 5)
        self.assertEqual(research_schema["properties"]["ideas"]["maxItems"], 5)
        self.assertEqual(
            research_schema["properties"]["ideas"]["items"]["properties"]["estimated_effort"]["enum"],
            ["tiny", "small", "medium", "large"],
        )
        self.assertEqual(
            research_schema["properties"]["ideas"]["items"]["properties"]["project_shape"]["enum"],
            ["quick_probe", "focused_project", "ambitious_direction"],
        )
        self.assertEqual(
            research_schema["properties"]["ideas"]["items"]["properties"]["priority"]["enum"],
            ["primary", "secondary"],
        )
        self.assertNotIn("backlog_ideas", research_schema["properties"])
        self.assertIn("updates", memory_schema["required"])
        self.assertEqual(memory_schema["properties"]["updates"]["maxItems"], 3)

    def test_write_agent_job_artifacts_creates_schema_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "agent_jobs" / "manifests" / "candidate-shortlists.jsonl"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(
                json.dumps(
                    {
                        "job_id": "candidate-shortlist-2026-05-25-arxiv",
                        "kind": "candidate_shortlist",
                        "output_path": "data/triage/shortlists/2026-05-25/arxiv.json",
                        "schema_path": "agent_jobs/schemas/candidate-shortlist.schema.json",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            write_agent_job_artifacts(root)

            self.assertTrue((root / "agent_jobs" / "schemas" / "applied-candidate-assessment.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "applied-candidate-shortlist.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "candidate-shortlist.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "episode-selection.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "review-record.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "source-dossier.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "memory-card-selection.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "research-ideas.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "schemas" / "memory-update.schema.json").exists())
            self.assertTrue((root / "agent_jobs" / "README.md").exists())

            source_schema = json.loads((root / "agent_jobs" / "schemas" / "source-dossier.schema.json").read_text())
            cleaned_manifest = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines()]
            self.assertIn("episode_angle", source_schema["required"])
            self.assertIn("research_dossier_markdown", source_schema["required"])
            self.assertIn("recommended_upload_sources", source_schema["required"])
            self.assertNotIn("schema_path", cleaned_manifest[0])

    def test_research_ideas_prompt_embeds_dossier_and_reviews(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            bundle_dir = episode_dir / "notebooklm_bundle"
            review_path = root / "data" / "reviews" / "arxiv-2604.01694.json"
            bundle_dir.mkdir(parents=True)
            review_path.parent.mkdir(parents=True)
            (episode_dir / "script.json").write_text(
                json.dumps({"episode_id": "episode-2026-05-12-01", "episode_angle": {"lead_angle": "Ethics gap"}}),
                encoding="utf-8",
            )
            (bundle_dir / "research_dossier.md").write_text(
                "### arxiv-2604.01694: Clinical ethics value profiles in medical LLMs",
                encoding="utf-8",
            )
            review_path.write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "Medical LLMs encode stable ethics value profiles.",
                        "citations": ["Review-local citation noise."],
                    }
                ),
                encoding="utf-8",
            )
            job = {
                "job_id": "episode-2026-05-12-01-research-ideas",
                "kind": "research_ideas",
                "episode_id": "episode-2026-05-12-01",
                "title": "Medical LLM ethics roundup",
                "episode_type": "frontier_ml_roundup",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "source_output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "research_ideas_markdown_path": "episodes/2026-05-12/01_peft/research_ideas.md",
            }

            prompt = build_research_ideas_prompt(job, root=root, version="v1")

        self.assertIn("Clinical ethics value profiles", prompt)
        self.assertIn("Medical LLMs encode stable ethics value profiles.", prompt)
        self.assertNotIn("Review-local citation noise.", prompt)
        self.assertIn("agent_jobs/schemas/research-ideas.schema.json", prompt)
        self.assertIn("episodes/2026-05-12/01_peft/research_ideas.md", prompt)
        self.assertIn("Do not exile ambitious ideas", prompt)
        self.assertIn("real serving stack", prompt)
        self.assertIn("authoring controls create false confidence", prompt)
        self.assertIn("quick probes, focused projects, or ambitious directions", prompt)
        self.assertIn("first slice to try without pretending the big version is unimportant", prompt)
        self.assertIn("not because it helps an episode", prompt)

    def test_research_ideas_prompt_versioning(self):
        job: dict[str, Any] = {
            "job_id": "episode-2026-05-12-01-research-ideas",
            "kind": "research_ideas",
            "episode_id": "episode-2026-05-12-01",
            "title": "Medical LLM ethics roundup",
            "episode_type": "frontier_ml_roundup",
            "paper_ids": ["arxiv-2604.01694"],
            "review_paths": ["data/reviews/arxiv-2604.01694.json"],
            "bundle_output_path": "episodes/2026-05-12/01_ethics/notebooklm_bundle/research_dossier.md",
            "research_ideas_markdown_path": "episodes/2026-05-12/01_ethics/research_ideas.md",
        }

        v1 = build_research_ideas_prompt(job, version="v1")
        v2 = build_research_ideas_prompt(job, version="v2")

        # The default selects v2, and the two versions differ in guidance.
        self.assertEqual(build_research_ideas_prompt(job), v2)
        self.assertNotEqual(v1, v2)

        # Versioning only swaps the guidance; both versions embed the same inputs.
        for prompt in (v1, v2):
            self.assertIn("agent_jobs/schemas/research-ideas.schema.json", prompt)
            self.assertIn("episodes/2026-05-12/01_ethics/research_ideas.md", prompt)
            self.assertIn(
                "episodes/2026-05-12/01_ethics/notebooklm_bundle/research_dossier.md", prompt
            )

        # v2 adds the count/distinctness/build-on-method guidance and rebalances the example pair.
        self.assertIn("Ideas must not overlap", v2)
        self.assertIn("build on, extend, generalize, or repurpose", v2)
        self.assertNotIn("authoring controls create false confidence", v2)

        # The env var overrides the default; an unknown value falls back to v2.
        with mock.patch.dict(os.environ, {"PAPER_RADIO_RESEARCH_IDEAS_PROMPT_VERSION": "v1"}):
            self.assertEqual(build_research_ideas_prompt(job), v1)
        with mock.patch.dict(os.environ, {"PAPER_RADIO_RESEARCH_IDEAS_PROMPT_VERSION": "bogus"}):
            self.assertEqual(build_research_ideas_prompt(job), v2)

    def test_source_dossier_prompt_embeds_review_records_without_citation_noise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_path = root / "data" / "reviews" / "arxiv-2604.01694.json"
            review_path.parent.mkdir(parents=True)
            review_path.write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "A compact adapter updates factual knowledge.",
                        "citations": ["Noisy local citation that should not be embedded in the prompt block."],
                    }
                ),
                encoding="utf-8",
            )
            angle_index_path = root / "data" / "series" / "episode_angles.jsonl"
            angle_index_path.parent.mkdir(parents=True)
            angle_index_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-live-uncontracted",
                        "episode_type": "comparison",
                        "episode_path": "episodes/2026-05-10/01_prior",
                        "lead_angle": "Live uncontracted angle",
                        "brief_summary": "Live uncontracted summary.",
                        "secondary_angles": ["baseline pressure"],
                        "angle_reuse_decision": "rotate",
                        "prior_episode_ids": [],
                        "what_to_vary_next_time": ["Do not force novelty when continuity is stronger."],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "kind": "source_dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "comparison",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "angle_history": [
                    {
                        "episode_id": "episode-2026-05-10-01",
                        "episode_type": "comparison",
                        "episode_path": "episodes/2026-05-10/01_prior",
                        "lead_angle": "Prior interface angle",
                        "brief_summary": "Prior episode used system interfaces as the lead framing.",
                        "secondary_angles": ["baseline pressure"],
                        "angle_reuse_decision": "rotate",
                        "prior_episode_ids": [],
                        "what_to_vary_next_time": ["Do not force novelty when continuity is stronger."],
                    }
                ],
            }

            prompt = build_source_dossier_prompt(job, root=root)

        self.assertIn("data/reviews/arxiv-2604.01694.json", prompt)
        self.assertIn("A compact adapter updates factual knowledge.", prompt)
        self.assertNotIn("Noisy local citation", prompt)
        self.assertIn("agent_jobs/schemas/source-dossier.schema.json", prompt)
        self.assertIn("episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md", prompt)
        self.assertIn("Series angle history", prompt)
        self.assertIn("Prior interface angle", prompt)
        self.assertIn("Prior episode used system interfaces as the lead framing.", prompt)
        self.assertNotIn("Live uncontracted angle", prompt)
        self.assertNotIn("Live uncontracted summary", prompt)
        self.assertIn("Reusing, extending, rotating, or hybridizing", prompt)
        self.assertIn("No durable memory cards were selected", prompt)

    def test_episode_selection_prompt_uses_current_reviews_without_angle_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_path = root / "data" / "reviews" / "arxiv-2604.01694.json"
            review_path.parent.mkdir(parents=True)
            review_path.write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "Current review evidence sentinel.",
                    }
                ),
                encoding="utf-8",
            )
            angle_index_path = root / "data" / "series" / "episode_angles.jsonl"
            angle_index_path.parent.mkdir(parents=True)
            angle_index_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-10-01",
                        "episode_type": "comparison",
                        "episode_path": "episodes/2026-05-10/01_prior",
                        "lead_angle": "Prior angle sentinel.",
                        "brief_summary": "Prior summary sentinel.",
                        "secondary_angles": ["baseline pressure"],
                        "angle_reuse_decision": "rotate",
                        "prior_episode_ids": [],
                        "what_to_vary_next_time": ["Keep future guidance available to dossier generation."],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            job = {
                "job_id": "episode-2026-05-12-01-selection",
                "kind": "episode_selection",
                "episode_id": "episode-2026-05-12-01",
                "title": "Current review portfolio",
                "episode_type": "frontier_ml_roundup",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "output_path": "episodes/2026-05-12/01_current/episode_selection.json",
                "max_selected": 1,
            }

            prompt = build_job_prompt(job, root=root)

        self.assertIn("Current review evidence sentinel.", prompt)
        self.assertNotIn("Prior angle sentinel.", prompt)
        self.assertNotIn("Prior summary sentinel.", prompt)

    def test_source_dossier_prompt_rejects_malformed_angle_history_snapshot(self):
        job = {
            "job_id": "episode-2026-05-12-01-dossier",
            "kind": "source_dossier",
            "episode_id": "episode-2026-05-12-01",
            "title": "Malformed history boundary",
            "episode_type": "comparison",
            "paper_ids": [],
            "review_paths": [],
            "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            "angle_history": "not-a-list",
        }

        with self.assertRaisesRegex(ValueError, "angle_history must be a list"):
            build_source_dossier_prompt(job)

    def test_candidate_shortlist_prompt_embeds_candidates_and_angle_context_without_blind_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data" / "candidates" / "2026-05-25" / "arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            candidate_path.write_text(
                json.dumps(
                    [
                        {
                            "paper_id": "arxiv-2605.23904",
                            "title": "SkillOpt: Executive Strategy for Self-Evolving Agent Skills",
                            "abstract": "Agent skills are optimized through scored rollouts and held-out validation.",
                            "categories": ["cs.AI", "cs.CL"],
                            "candidate_preset": "frontier",
                            "candidate_queries": ["frontier_ml"],
                            "candidate_query_labels": ["Frontier ML"],
                            "source_query_category_groups": [["cs.LG", "cs.CL", "cs.AI"]],
                            "trusted_orgs": ["Google (DeepMind / Research)"],
                            "affiliation_source": "html",
                            "venue_acceptance": "ICML 2026",
                            "hf_daily_upvotes": 42,
                            "pdf_url": "https://arxiv.org/pdf/2605.23904",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            angle_index_path = root / "data" / "series" / "episode_angles.jsonl"
            angle_index_path.parent.mkdir(parents=True)
            angle_index_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-20-01",
                        "episode_type": "frontier_ml_roundup",
                        "episode_path": "episodes/2026-05-20/01_frontier",
                        "lead_angle": "Prior agent skills angle",
                        "brief_summary": "Prior episode focused on agent skill construction.",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            job = {
                "job_id": "candidate-shortlist-2026-05-25-arxiv",
                "kind": "candidate_shortlist",
                "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                "output_path": "data/triage/shortlists/2026-05-25/arxiv.json",
                "max_selected": 10,
                "episode_type": "frontier_ml_roundup",
            }

            prompt = build_job_prompt(job, root=root)

        self.assertIn("arxiv-2605.23904", prompt)
        self.assertIn("SkillOpt", prompt)
        self.assertIn("Frontier ML", prompt)
        self.assertIn("source_query_category_groups", prompt)
        self.assertIn('"affiliation_source": "html"', prompt)
        self.assertIn('"venue_acceptance": "ICML 2026"', prompt)
        self.assertIn('"hf_daily_upvotes": 42', prompt)
        self.assertIn("Prior agent skills angle", prompt)
        self.assertIn("agent_jobs/schemas/candidate-shortlist.schema.json", prompt)
        self.assertIn("data/triage/shortlists/2026-05-25/arxiv.json", prompt)
        self.assertIn("Do not", prompt)
        self.assertIn("blindly reuse previous Paper Radio themes", prompt)
        self.assertNotIn("pdf_url", prompt)

    def test_promote_memory_prompt_embeds_current_episode_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            bundle_dir = episode_dir / "notebooklm_bundle"
            bundle_dir.mkdir(parents=True)
            (episode_dir / "memory_note.md").write_text(
                "# Memory Note\n\nReusable benchmark warning.",
                encoding="utf-8",
            )
            (bundle_dir / "research_dossier.md").write_text("# Dossier\n\nCurrent source material.", encoding="utf-8")
            vocab_path = root / "data" / "memory" / "vocab.json"
            vocab_path.parent.mkdir(parents=True)
            vocab_path.write_text('{"tags": {}}\n', encoding="utf-8")
            job = {
                "job_id": "episode-2026-05-12-01-promote-memory",
                "kind": "promote_memory",
                "episode_id": "episode-2026-05-12-01",
                "output_path": "episodes/2026-05-12/01_peft/memory_update.json",
                "memory_note_path": "episodes/2026-05-12/01_peft/memory_note.md",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "vocab_path": "data/memory/vocab.json",
                "candidate_card_paths": [],
            }

            prompt = build_job_prompt(job, root=root)

        self.assertIn("Reusable benchmark warning.", prompt)
        self.assertIn("Current source material.", prompt)
        self.assertIn('{"tags": {}}', prompt)
        self.assertIn("episodes/2026-05-12/01_peft/memory_update.json", prompt)
        self.assertIn("agent_jobs/schemas/memory-update.schema.json", prompt)

    def test_memory_card_selection_prompt_embeds_compact_card_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            card_path = root / "data" / "memory" / "cards" / "red-flag" / "proxy-workflow-validation.md"
            review_path = root / "data" / "reviews" / "arxiv-2604.01694.json"
            card_path.parent.mkdir(parents=True)
            review_path.parent.mkdir(parents=True)
            card_path.write_text(
                "---\n"
                "id: proxy-workflow-validation\n"
                "type: red-flag\n"
                'tags: ["proxy-workflow-validation"]\n'
                'aliases: ["workflow unit of proof"]\n'
                "one_line: Use when a paper validates a proxy as if it proved a workflow decision.\n"
                'use_when: ["The paper claims domain workflow value from proxy evidence."]\n'
                'do_not_use_when: ["The paper only reports a narrow mechanism result."]\n'
                'review_questions: ["What is the measured unit and the action unit?"]\n'
                "---\n\n"
                "## Reusable Framing\n\nProxy workflow validation is a reusable review lens.\n",
                encoding="utf-8",
            )
            review_path.write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "The paper claims a workflow improvement from a proxy benchmark.",
                    }
                ),
                encoding="utf-8",
            )
            job = {
                "job_id": "episode-2026-05-12-01-memory-card-selection",
                "kind": "memory_card_selection",
                "episode_id": "episode-2026-05-12-01",
                "title": "Workflow validation roundup",
                "episode_type": "comparison",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "candidate_card_paths": ["data/memory/cards/red-flag/proxy-workflow-validation.md"],
                "output_path": "episodes/2026-05-12/01_peft/memory_card_selection.json",
            }

            prompt = build_job_prompt(job, root=root)

        self.assertIn("agent_jobs/schemas/memory-card-selection.schema.json", prompt)
        self.assertIn("proxy-workflow-validation", prompt)
        self.assertIn("Use when a paper validates a proxy", prompt)
        self.assertIn("The paper claims a workflow improvement", prompt)


if __name__ == "__main__":
    unittest.main()
