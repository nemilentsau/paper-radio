import { PaperDecisionButtons } from "@/components/PaperDecisionButtons";
import { StatusBadge } from "@/components/StatusBadge";
import { score } from "@/lib/format";
import { getEditorialIndex } from "@/lib/python";

export const dynamic = "force-dynamic";

export default async function PapersPage() {
  const index = await getEditorialIndex();
  const papers = [...index.papers].sort((a, b) => {
    const aScore = a.review.podcast_score ?? a.podcast_score_estimate ?? 0;
    const bScore = b.review.podcast_score ?? b.podcast_score_estimate ?? 0;
    return bScore - aScore;
  });

  return (
    <div className="space-y-6">
      <section className="border-b border-line pb-5">
        <p className="text-sm font-semibold uppercase tracking-wide text-accent">Paper queue</p>
        <h1 className="mt-2 text-3xl font-semibold text-ink">Triage, Star, Save</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
          Generated papers joined with review scores, episode usage, and human decisions.
        </p>
      </section>

      <section className="overflow-hidden border border-line bg-white">
        <div className="grid grid-cols-[1.2fr_90px_90px_120px_220px] gap-3 border-b border-line bg-paper px-4 py-3 text-xs font-semibold uppercase text-slate-600">
          <span>Paper</span>
          <span>Research</span>
          <span>Podcast</span>
          <span>Status</span>
          <span>Decision</span>
        </div>
        <div className="divide-y divide-line">
          {papers.map((paper) => (
            <article
              key={paper.paper_id}
              className="grid grid-cols-[1.2fr_90px_90px_120px_220px] gap-3 px-4 py-4"
            >
              <div>
                <h2 className="font-semibold text-ink">{paper.title}</h2>
                <p className="mt-1 text-xs text-slate-500">
                  {paper.paper_id} · {paper.source_types.join(", ") || paper.source}
                </p>
                {paper.triage_rationale ? (
                  <p className="mt-2 line-clamp-2 text-sm leading-6 text-slate-700">{paper.triage_rationale}</p>
                ) : null}
                {paper.episode_usage.length ? (
                  <p className="mt-2 text-xs text-slate-500">Used in {paper.episode_usage.join(", ")}</p>
                ) : null}
              </div>
              <div className="text-sm font-semibold text-slate-800">
                {score(paper.review.research_score ?? paper.research_score_estimate)}
              </div>
              <div className="text-sm font-semibold text-slate-800">
                {score(paper.review.podcast_score ?? paper.podcast_score_estimate)}
              </div>
              <div>
                <StatusBadge status={paper.editorial?.status ?? paper.triage_decision ?? paper.status} />
              </div>
              <PaperDecisionButtons paper={paper} />
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
