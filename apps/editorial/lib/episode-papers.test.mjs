import assert from "node:assert/strict";
import test from "node:test";

import { resolveEpisodePapers } from "./episode-papers.ts";

function reviewSnapshot({ episodePath, score, status, title }) {
  const paperId = "arxiv-2607.00001";
  return {
    paper_id: paperId,
    source: "arxiv",
    source_id: "2607.00001",
    source_version_id: "2607.00001v1",
    title,
    authors: ["Ada Lovelace"],
    categories: ["cs.LG"],
    source_query_memberships: ["machine_learning"],
    submitted_at: "2026-07-09T12:00:00Z",
    updated_at: "2026-07-09T12:00:00Z",
    abstract_url: "https://arxiv.org/abs/2607.00001",
    pdf_url: "https://arxiv.org/pdf/2607.00001",
    episode_path: episodePath,
    listing_date: episodePath.split("/")[1],
    selected: status === "selected",
    reviewed: true,
    review_status: "executed",
    episode_decision: { status, paper_id: paperId },
    reviewed_papers_path: `${episodePath}/audit/reviewed_papers.json`,
    review_path: `${episodePath}/audit/reviews/${paperId}.json`,
    run_receipt_path: `${episodePath}/audit/run_receipt.json`,
    executed_at: "2026-07-12T22:00:00Z",
    agent: "codex",
    review: {
      exists: true,
      research_score: score,
      podcast_score: 8,
      overclaim_score: 5,
      replication_interest: 7,
      verdict: `${title} verdict`,
    },
  };
}

function episodeRow(snapshot) {
  return {
    episode_path: snapshot.episode_path,
    paper_ids: [snapshot.paper_id],
    reviewed_papers: [snapshot],
  };
}

function globalPaper(snapshot) {
  return {
    paper_id: snapshot.paper_id,
    title: snapshot.title,
    source: snapshot.source,
    source_id: snapshot.source_id,
    categories: snapshot.categories,
    source_types: ["applied"],
    status: snapshot.episode_decision.status,
    triage_decision: "",
    triage_rationale: "",
    research_score_estimate: null,
    podcast_score_estimate: null,
    selected: snapshot.selected,
    reviewed: true,
    review_status: snapshot.review_status,
    review: snapshot.review,
    review_snapshots: [snapshot],
    episode_usage: [snapshot.episode_path],
    editorial: null,
    paths: { review_json: snapshot.review_path },
  };
}

test("older episode resolves its own title score and selection status", () => {
  const olderPath = "episodes/2026-07-09/01_frontier_ml_roundup";
  const newerPath = "episodes/2026-07-10/02_applied_domain_ml_roundup";
  const older = reviewSnapshot({ episodePath: olderPath, score: 4, status: "selected", title: "Older title" });
  const newer = reviewSnapshot({ episodePath: newerPath, score: 9, status: "rejected", title: "Newer title" });
  const latestGlobalPaper = globalPaper(newer);

  const result = resolveEpisodePapers(episodeRow(older), [latestGlobalPaper]);

  assert.deepEqual(result.missingPaperIds, []);
  assert.equal(result.papers[0].title, "Older title");
  assert.equal(result.papers[0].review.research_score, 4);
  assert.equal(result.papers[0].status, "selected");
  assert.equal(result.papers[0].selected, true);
  assert.equal(latestGlobalPaper.review.research_score, 9);
  assert.equal(latestGlobalPaper.status, "rejected");
});

test("global paper does not satisfy a missing episode-local snapshot", () => {
  const newerPath = "episodes/2026-07-10/02_applied_domain_ml_roundup";
  const newer = reviewSnapshot({ episodePath: newerPath, score: 9, status: "rejected", title: "Newer title" });
  const episode = episodeRow(newer);
  episode.episode_path = "episodes/2026-07-09/01_frontier_ml_roundup";
  episode.reviewed_papers = [];

  const result = resolveEpisodePapers(episode, [globalPaper(newer)]);

  assert.deepEqual(result.papers, []);
  assert.deepEqual(result.missingPaperIds, [newer.paper_id]);
});
