import type { EpisodeRow, PaperRow } from "./types";

export type PaperStream = "all" | "frontier" | "applied";

export function paperResearchScore(paper: PaperRow) {
  return paper.review.research_score ?? paper.research_score_estimate;
}

export function paperPodcastScore(paper: PaperRow) {
  return paper.review.podcast_score ?? paper.podcast_score_estimate;
}

export function paperStatus(paper: PaperRow) {
  return paper.editorial?.status ?? paper.triage_decision ?? paper.status;
}

export function paperSummary(paper: PaperRow) {
  return paper.review.verdict || paper.triage_rationale;
}

export function episodePathToHref(episodePath: string) {
  const match = /^episodes\/([^/]+)\/([^/]+)$/.exec(episodePath);
  return match ? `/episodes/${match[1]}/${match[2]}` : "";
}

export function episodeStream(episode: EpisodeRow): Exclude<PaperStream, "all"> | "other" {
  if (episode.episode_type.includes("frontier")) return "frontier";
  if (episode.episode_type.includes("applied")) return "applied";
  return "other";
}

export function streamLabel(stream: PaperStream) {
  if (stream === "frontier") return "Frontier";
  if (stream === "applied") return "Applied";
  return "All";
}

export function filterPapersByStream(
  papers: PaperRow[],
  stream: PaperStream,
  episodeByPath: Map<string, EpisodeRow>,
) {
  if (stream === "all") return papers;
  return papers.filter((paper) =>
    paper.episode_usage.some((episodePath) => {
      const episode = episodeByPath.get(episodePath);
      return episode ? episodeStream(episode) === stream : false;
    }),
  );
}
