"use client";

import { useState } from "react";
import Link from "next/link";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { PaperDecisionButtons } from "@/components/PaperDecisionButtons";
import { score } from "@/lib/format";
import type { PaperRow } from "@/lib/types";

type EpisodePapersWorkspaceProps = {
  papers: PaperRow[];
  selectedPaper: PaperRow | null;
  selectedReview: Record<string, unknown> | null;
  date: string;
  slug: string;
};

export function EpisodePapersWorkspace({
  papers,
  selectedPaper,
  selectedReview,
  date,
  slug,
}: EpisodePapersWorkspaceProps) {
  const [isSelectorOpen, setIsSelectorOpen] = useState(true);

  return (
    <section className={`grid gap-4 ${isSelectorOpen ? "xl:grid-cols-[360px_minmax(0,1fr)]" : "xl:grid-cols-[48px_minmax(0,1fr)]"}`}>
      <EpisodePaperSelector
        papers={papers}
        selectedPaperId={selectedPaper?.paper_id ?? ""}
        date={date}
        slug={slug}
        isOpen={isSelectorOpen}
        onToggle={() => setIsSelectorOpen((value) => !value)}
      />
      <PaperReviewPanel paper={selectedPaper} review={selectedReview} />
    </section>
  );
}

function EpisodePaperSelector({
  papers,
  selectedPaperId,
  date,
  slug,
  isOpen,
  onToggle,
}: {
  papers: PaperRow[];
  selectedPaperId: string;
  date: string;
  slug: string;
  isOpen: boolean;
  onToggle: () => void;
}) {
  if (!isOpen) {
    return (
      <aside className="sticky top-3 z-10 self-start border border-line bg-white">
        <button
          type="button"
          onClick={onToggle}
          title="Show papers"
          aria-label="Show papers"
          className="flex h-11 w-11 items-center justify-center text-slate-600 hover:bg-paper hover:text-accent"
        >
          <PanelLeftOpen className="h-4 w-4" aria-hidden />
        </button>
        <div className="border-t border-line px-1.5 py-2 text-center text-[11px] font-semibold text-slate-500">
          {papers.length}
        </div>
      </aside>
    );
  }

  return (
    <aside className="sticky top-3 z-10 max-h-[calc(100vh-1.5rem)] self-start overflow-hidden border border-line bg-white">
      <div className="flex items-start justify-between gap-3 border-b border-line px-3 py-3">
        <div>
          <h2 className="text-base font-semibold text-ink">Episode Papers</h2>
          <p className="mt-1 text-xs font-semibold text-slate-500">{papers.length} papers in this episode</p>
        </div>
        <button
          type="button"
          onClick={onToggle}
          title="Collapse papers"
          aria-label="Collapse papers"
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-line text-slate-600 hover:bg-paper hover:text-accent"
        >
          <PanelLeftClose className="h-4 w-4" aria-hidden />
        </button>
      </div>
      <div className="max-h-[calc(100vh-5.75rem)] divide-y divide-line overflow-y-auto">
        {papers.map((paper) => {
          const isSelected = paper.paper_id === selectedPaperId;
          const researchScore = paper.review.research_score ?? paper.research_score_estimate;
          const podcastScore = paper.review.podcast_score ?? paper.podcast_score_estimate;
          return (
            <Link
              key={paper.paper_id}
              href={`/episodes/${date}/${slug}?tab=papers&paper=${paper.paper_id}`}
              className={`block px-3 py-3 ${
                isSelected ? "bg-paper text-ink" : "bg-white text-slate-700 hover:bg-paper/70"
              }`}
            >
              <p className={`line-clamp-2 text-sm font-semibold leading-5 ${isSelected ? "text-accent" : "text-ink"}`}>
                {paper.title}
              </p>
              <p className="mt-1 truncate text-xs font-semibold text-slate-500">{paper.paper_id}</p>
              <div className="mt-2 flex flex-wrap gap-1.5 text-[11px] font-semibold text-slate-600">
                <span className="rounded border border-line bg-white px-1.5 py-0.5">R {score(researchScore)}</span>
                <span className="rounded border border-line bg-white px-1.5 py-0.5">P {score(podcastScore)}</span>
              </div>
            </Link>
          );
        })}
      </div>
    </aside>
  );
}

function PaperReviewPanel({ paper, review }: { paper: PaperRow | null; review: Record<string, unknown> | null }) {
  if (!paper) {
    return (
      <article className="border border-line bg-white p-4 text-sm text-slate-600">
        Select a paper to inspect its review.
      </article>
    );
  }
  if (!review) {
    return (
      <article className="border border-line bg-white p-4">
        <p className="text-xs font-semibold text-slate-500">{paper.paper_id}</p>
        <h2 className="mt-1 text-xl font-semibold leading-7 text-ink">{paper.title}</h2>
        <p className="mt-3 text-sm text-slate-600">No review record found for this paper.</p>
      </article>
    );
  }
  return (
    <article className="min-w-0 border border-line bg-white">
      <div className="border-b border-line px-4 py-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-slate-500">{paper.paper_id}</p>
            <h2 className="mt-1 max-w-5xl text-xl font-semibold leading-7 text-ink">{paper.title}</h2>
            <div className="mt-3 flex flex-wrap gap-2 text-xs font-semibold text-slate-700">
              <span className="rounded-md border border-line px-2 py-1">
                Research {formatUnknownScore(review.research_score)}
              </span>
              <span className="rounded-md border border-line px-2 py-1">
                Podcast {formatUnknownScore(review.podcast_score)}
              </span>
              <span className="rounded-md border border-line px-2 py-1">
                Overclaim {formatUnknownScore(review.overclaim_score)}
              </span>
            </div>
          </div>
          <PaperDecisionButtons paper={paper} />
        </div>
      </div>
      <div className="grid gap-x-8 gap-y-1 px-4 py-4 2xl:grid-cols-2">
        <ReviewField title="Claim" value={review.one_line_claim} priority />
        <ReviewField title="What They Tested" value={review.what_they_tested} priority />
        <ReviewField title="Strongest Point" value={review.strongest_point} />
        <ReviewField title="Weakest Point" value={review.weakest_point} />
        <ReviewField title="Verdict" value={review.verdict} priority />
        <ReviewList title="Missing Baselines" value={review.missing_baselines} />
        <ReviewList title="Missing Ablations" value={review.missing_ablations} />
        <ReviewList title="Red Flags" value={review.red_flags} tone="coral" />
        <ReviewList title="Positive Signals" value={review.positive_signals} />
      </div>
    </article>
  );
}

function ReviewField({ title, value, priority = false }: { title: string; value: unknown; priority?: boolean }) {
  const text = typeof value === "string" ? value.trim() : "";
  if (!text) return null;
  return (
    <section className={priority ? "mt-3 2xl:col-span-2" : "mt-3"}>
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      <p className="mt-1 text-sm leading-6 text-slate-700">{text}</p>
    </section>
  );
}

function ReviewList({ title, value, tone = "slate" }: { title: string; value: unknown; tone?: "slate" | "coral" }) {
  const items = Array.isArray(value)
    ? value.filter((item): item is string => typeof item === "string" && item.trim().length > 0)
    : [];
  if (!items.length) return null;
  return (
    <section className="mt-4">
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      <ul
        className={`mt-1 list-disc space-y-1 pl-5 text-sm leading-6 ${
          tone === "coral" ? "text-coral" : "text-slate-700"
        }`}
      >
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

function formatUnknownScore(value: unknown) {
  return typeof value === "number" ? value.toFixed(1) : "-";
}
