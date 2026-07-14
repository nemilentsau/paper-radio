import type { EpisodeRow, PaperRow, ReviewSnapshot } from "./types";

type EpisodePaperSource = Pick<EpisodeRow, "episode_path" | "paper_ids" | "reviewed_papers">;

export function resolveEpisodePapers(
  episode: EpisodePaperSource,
  globalPapers: PaperRow[],
): { papers: PaperRow[]; missingPaperIds: string[] } {
  const globalById = new Map(globalPapers.map((paper) => [paper.paper_id, paper]));
  const snapshotById = new Map(
    episode.reviewed_papers
      .filter((snapshot) => snapshot.episode_path === episode.episode_path)
      .map((snapshot) => [snapshot.paper_id, snapshot]),
  );
  const papers: PaperRow[] = [];
  const missingPaperIds: string[] = [];
  for (const paperId of episode.paper_ids) {
    const snapshot = snapshotById.get(paperId);
    if (!snapshot) {
      missingPaperIds.push(paperId);
      continue;
    }
    papers.push(paperFromEpisodeSnapshot(snapshot, globalById.get(paperId)));
  }
  return { papers, missingPaperIds };
}

function paperFromEpisodeSnapshot(snapshot: ReviewSnapshot, globalPaper: PaperRow | undefined): PaperRow {
  const status = snapshot.episode_decision?.status ?? (snapshot.selected ? "selected" : "reviewed");
  return {
    paper_id: snapshot.paper_id,
    title: snapshot.title,
    source: snapshot.source,
    source_id: snapshot.source_id,
    categories: snapshot.categories,
    source_types: [],
    status,
    triage_decision: "",
    triage_rationale: "",
    research_score_estimate: null,
    podcast_score_estimate: null,
    selected: snapshot.selected,
    reviewed: snapshot.reviewed,
    review_status: snapshot.review_status,
    review: snapshot.review,
    review_snapshots: globalPaper?.review_snapshots ?? [snapshot],
    episode_usage: globalPaper?.episode_usage ?? (snapshot.selected ? [snapshot.episode_path] : []),
    editorial: globalPaper?.editorial ?? null,
    paths: {
      paper_json: snapshot.reviewed_papers_path,
      paper_markdown: "",
      review_json: snapshot.review_path,
      run_receipt: snapshot.run_receipt_path,
    },
  };
}
