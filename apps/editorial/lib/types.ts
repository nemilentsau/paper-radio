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

export type EpisodeRow = {
  episode_path: string;
  episode_id: string;
  title: string;
  episode_type: string;
  date: string;
  slug: string;
  paper_ids: string[];
  paper_count: number;
  lead_angle: string;
  brief_summary: string;
  audit: Partial<AuditReport>;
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
  review: {
    exists: boolean;
    research_score: number | null;
    podcast_score: number | null;
    overclaim_score: number | null;
    replication_interest: number | null;
    verdict: string;
  };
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

