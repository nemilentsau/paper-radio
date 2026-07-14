export type AuditReport = {
  episode_path: string;
  episode_id: string;
  paper_count: number;
  status: "ok" | "error" | string;
  errors: string[];
  warnings: string[];
};

export type EditorialOverlay = {
  status: string;
  notes: string;
  tags?: string[];
  updated_at: string;
};

export type EpisodeDecision = {
  status: "selected" | "rejected";
  paper_id: string;
  episode_role?: string;
  selection_rationale?: string;
  rejection_rationale?: string;
  research_score?: number;
  podcast_score?: number;
};

export type ReviewSummary = {
  exists: boolean;
  research_score: number | null;
  podcast_score: number | null;
  overclaim_score: number | null;
  replication_interest: number | null;
  verdict: string;
};

export type ReviewSnapshot = {
  paper_id: string;
  source: string;
  source_id: string;
  source_version_id: string;
  title: string;
  authors: string[];
  categories: string[];
  source_query_memberships: string[];
  submitted_at: string;
  updated_at: string;
  abstract_url: string;
  pdf_url: string;
  episode_path: string;
  listing_date: string;
  selected: boolean;
  reviewed: boolean;
  review_status: "executed" | "reused" | string;
  episode_decision: EpisodeDecision | null;
  reviewed_papers_path: string;
  review_path: string;
  run_receipt_path: string;
  executed_at: string;
  agent: string;
  review: ReviewSummary;
};

export type EpisodeCapsule = {
  candidate_universe_path: string;
  reviewed_papers_path: string;
  selection_path: string;
  run_receipt_path: string;
  reviews_path: string;
  listing_date?: string;
  executed_at?: string;
  agent?: string;
  source_git?: { commit?: string; dirty?: boolean };
  validation_status?: string;
};

export type EpisodeRow = {
  episode_path: string;
  episode_id: string;
  title: string;
  episode_type: string;
  date: string;
  slug: string;
  paper_ids: string[];
  paper_count: number;
  reviewed_papers: ReviewSnapshot[];
  reviewed_paper_count: number;
  lead_angle: string;
  brief_summary: string;
  audit: Partial<AuditReport>;
  usage: {
    run_id?: string;
    call_count?: number;
    token_usage_totals?: Record<string, number>;
    elapsed_seconds_total?: number;
  };
  capsule: EpisodeCapsule;
  editorial: EditorialOverlay | null;
  artifacts: Record<string, { path: string; exists: boolean }>;
};

export type PaperRow = {
  paper_id: string;
  title: string;
  source: string;
  source_id: string;
  categories: string[];
  source_types: string[];
  status: string;
  triage_decision: string;
  triage_rationale: string;
  research_score_estimate: number | null;
  podcast_score_estimate: number | null;
  selected: boolean;
  reviewed: boolean;
  review_status: "executed" | "reused" | string;
  review: ReviewSummary;
  review_snapshots: ReviewSnapshot[];
  episode_usage: string[];
  editorial: EditorialOverlay | null;
  paths: Record<string, string>;
};

export type ResearchIdea = {
  idea_id: string;
  title: string;
  status: string;
  notes: string;
  paper_ids: string[];
  tags: string[];
  updated_at: string;
};

export type EditorialIndex = {
  episodes: EpisodeRow[];
  papers: PaperRow[];
  research_ideas: ResearchIdea[];
  counts: {
    episodes: number;
    papers: number;
    research_ideas: number;
    starred_papers: number;
  };
};
