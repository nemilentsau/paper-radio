import Link from "next/link";
import { score, titleCase } from "@/lib/format";
import type { PaperRow } from "@/lib/types";
import { PaperDecisionButtons } from "./PaperDecisionButtons";

export function PaperCard({
  paper,
  showUsage = true,
  showActions = true,
  reviewHref,
  selected = false,
}: {
  paper: PaperRow;
  showUsage?: boolean;
  showActions?: boolean;
  reviewHref?: string;
  selected?: boolean;
}) {
  const researchScore = paper.review.research_score ?? paper.research_score_estimate;
  const podcastScore = paper.review.podcast_score ?? paper.podcast_score_estimate;
  const status = paper.editorial?.status ?? paper.triage_decision ?? paper.status;
  const summary = paper.review.verdict || paper.triage_rationale;

  return (
    <article className={`border-b border-line py-4 last:border-b-0 ${selected ? "bg-paper/70 px-3" : ""}`}>
      <div className="flex flex-col gap-3 xl:flex-row xl:items-start xl:justify-between">
        <div className="min-w-0">
          <h3 className="text-base font-semibold leading-6 text-ink">
            {reviewHref ? (
              <Link href={reviewHref} className="hover:text-accent">
                {paper.title}
              </Link>
            ) : (
              paper.title
            )}
          </h3>
          <p className="mt-1 text-xs font-semibold text-slate-500">
            {paper.paper_id}
            {paper.source_types.length ? ` · ${paper.source_types.join(", ")}` : paper.source ? ` · ${paper.source}` : ""}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2 text-xs font-semibold">
          <Score label="Research" value={researchScore} />
          <Score label="Podcast" value={podcastScore} />
          {status ? <span className="rounded-md bg-paper px-2 py-1 text-slate-600">{titleCase(status)}</span> : null}
        </div>
      </div>

      {summary ? <p className="mt-3 max-w-5xl text-sm leading-6 text-slate-700">{summary}</p> : null}

      <div className="mt-3 flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        {showUsage && paper.episode_usage.length ? (
          <div className="flex flex-wrap gap-2 text-xs font-semibold text-slate-500">
            {paper.episode_usage.map((episodePath) => {
              const href = episodePathToHref(episodePath);
              return href ? (
                <Link key={episodePath} href={href} className="hover:text-accent hover:underline">
                  {episodePath}
                </Link>
              ) : (
                <span key={episodePath}>{episodePath}</span>
              );
            })}
          </div>
        ) : null}
        {showActions ? <PaperDecisionButtons paper={paper} /> : null}
      </div>
    </article>
  );
}

function Score({ label, value }: { label: string; value: number | null | undefined }) {
  return (
    <span className="rounded-md border border-line bg-white px-2 py-1 text-slate-700">
      {label} {score(value)}
    </span>
  );
}

function episodePathToHref(episodePath: string) {
  const match = /^episodes\/([^/]+)\/([^/]+)$/.exec(episodePath);
  return match ? `/episodes/${match[1]}/${match[2]}` : "";
}
