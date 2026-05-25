import fs from "node:fs/promises";
import path from "node:path";
import Link from "next/link";
import { notFound } from "next/navigation";
import { AlertTriangle, ArrowLeft, CircleX } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { EpisodeReviewForm } from "@/components/EpisodeReviewForm";
import { PaperCard } from "@/components/PaperCard";
import { getEditorialIndex, repoRoot } from "@/lib/python";
import type { EpisodeRow, PaperRow } from "@/lib/types";

export const dynamic = "force-dynamic";

type EpisodeTab = "dossier" | "papers" | "handoff";

export default async function EpisodeDetailPage({
  params,
  searchParams,
}: {
  params: Promise<{ date: string; slug: string }>;
  searchParams: Promise<{ tab?: string; paper?: string }>;
}) {
  const { date, slug } = await params;
  const { tab: requestedTab, paper: requestedPaperId } = await searchParams;
  const activeTab = parseEpisodeTab(requestedTab);
  const index = await getEditorialIndex();
  const episode = index.episodes.find((item) => item.date === date && item.slug === slug);
  if (!episode) notFound();

  const dossier = await readTextIfExists(
    path.join(repoRoot, episode.episode_path, "notebooklm_bundle", "research_dossier.md"),
  );
  const handoff = await readTextIfExists(path.join(repoRoot, episode.episode_path, "notebooklm_bundle", "HANDOFF.md"));
  const papers = episode.paper_ids
    .map((paperId) => index.papers.find((paper) => paper.paper_id === paperId))
    .filter(isPaper);
  const selectedPaper = papers.find((paper) => paper.paper_id === requestedPaperId) ?? papers[0] ?? null;
  const selectedReview = selectedPaper
    ? await readJsonIfExists(path.join(repoRoot, "data", "reviews", `${selectedPaper.paper_id}.json`))
    : null;
  const errors = episode.audit.errors ?? [];
  const warnings = episode.audit.warnings ?? [];

  return (
    <div className="space-y-5">
      <Link href="/" className="inline-flex items-center gap-2 text-sm font-semibold text-accent hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Episodes
      </Link>

      <section className="border-b border-line pb-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1">
            <h1 className="text-3xl font-semibold text-ink">{episode.title}</h1>
            {episode.lead_angle ? (
              <p className="mt-2 text-base font-semibold text-slate-700">{episode.lead_angle}</p>
            ) : null}
            {episode.brief_summary ? (
              <p className="mt-1 text-sm leading-6 text-slate-600">{episode.brief_summary}</p>
            ) : null}
          </div>
          <div className="flex flex-wrap gap-2 lg:justify-end">
            <HealthSignals errors={errors} warnings={warnings} />
          </div>
        </div>
      </section>

      <EpisodeTabs date={date} slug={slug} activeTab={activeTab} paperCount={papers.length} />

      {activeTab === "dossier" ? <DossierTab text={dossier} episode={episode} /> : null}
      {activeTab === "papers" ? (
        <section className="border border-line bg-white p-4">
          <div className="flex flex-col gap-1 border-b border-line pb-3">
            <h2 className="text-xl font-semibold text-ink">Episode Papers</h2>
            <p className="text-sm text-slate-600">Click a paper to inspect its full review.</p>
          </div>
          <div className="grid gap-5 xl:grid-cols-[minmax(0,0.9fr)_minmax(360px,0.65fr)]">
            <div>
              {papers.map((paper) => (
                <PaperCard
                  key={paper.paper_id}
                  paper={paper}
                  showUsage={false}
                  reviewHref={`/episodes/${date}/${slug}?tab=papers&paper=${paper.paper_id}`}
                  selected={selectedPaper?.paper_id === paper.paper_id}
                />
              ))}
            </div>
            <PaperReviewPanel paper={selectedPaper} review={selectedReview} />
          </div>
        </section>
      ) : null}
      {activeTab === "handoff" ? <MarkdownPanel title="Handoff" text={handoff} /> : null}
    </div>
  );
}

async function readTextIfExists(filePath: string) {
  try {
    return await fs.readFile(filePath, "utf-8");
  } catch {
    return "";
  }
}

async function readJsonIfExists(filePath: string) {
  try {
    const text = await fs.readFile(filePath, "utf-8");
    const value = JSON.parse(text) as unknown;
    return isRecord(value) ? value : null;
  } catch {
    return null;
  }
}

function isPaper(value: PaperRow | undefined): value is PaperRow {
  return Boolean(value);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function HealthSignals({ errors, warnings }: { errors: string[]; warnings: string[] }) {
  return (
    <>
      {errors.length ? (
        <SignalTooltip tone="error" count={errors.length} messages={errors.map(humanizeIssue)} />
      ) : null}
      {warnings.length ? (
        <SignalTooltip tone="warning" count={warnings.length} messages={warnings.map(humanizeIssue)} />
      ) : null}
    </>
  );
}

function SignalTooltip({
  tone,
  count,
  messages,
}: {
  tone: "error" | "warning";
  count: number;
  messages: string[];
}) {
  const Icon = tone === "error" ? CircleX : AlertTriangle;
  const color = tone === "error" ? "text-coral" : "text-olive";
  const border = tone === "error" ? "border-coral/30" : "border-olive/30";
  return (
    <span className="group relative inline-flex">
      <button
        type="button"
        aria-label={messages.join(" ")}
        className={`inline-flex items-center gap-1 rounded-md px-1 text-sm font-semibold ${color}`}
      >
        <Icon className="h-4 w-4" aria-hidden />
        {count}
      </button>
      <span
        role="tooltip"
        className={`pointer-events-none absolute right-0 top-7 z-20 hidden w-72 border ${border} bg-white p-3 text-left text-xs font-medium leading-5 text-slate-700 shadow-lg group-hover:block group-focus-within:block`}
      >
        {messages.map((message) => (
          <span key={message} className="block">
            {message}
          </span>
        ))}
      </span>
    </span>
  );
}

function humanizeIssue(issue: string) {
  if (issue.includes("audio_review.json is missing")) {
    return "Audio review has not been added yet.";
  }
  return issue;
}

function EpisodeTabs({
  date,
  slug,
  activeTab,
  paperCount,
}: {
  date: string;
  slug: string;
  activeTab: EpisodeTab;
  paperCount: number;
}) {
  const tabs: Array<{ key: EpisodeTab; label: string; count?: number }> = [
    { key: "dossier", label: "Research Dossier" },
    { key: "papers", label: "Papers", count: paperCount },
    { key: "handoff", label: "Handoff" },
  ];
  return (
    <nav className="flex flex-wrap gap-2 border-b border-line" aria-label="Episode sections">
      {tabs.map((tab) => {
        const isActive = activeTab === tab.key;
        return (
          <Link
            key={tab.key}
            href={`/episodes/${date}/${slug}?tab=${tab.key}`}
            className={`border-b-2 px-3 py-2 text-sm font-semibold ${
              isActive
                ? "border-accent text-accent"
                : "border-transparent text-slate-600 hover:border-line hover:text-ink"
            }`}
          >
            {tab.label}
            {typeof tab.count === "number" ? <span className="ml-2 text-xs text-slate-500">{tab.count}</span> : null}
          </Link>
        );
      })}
    </nav>
  );
}

function parseEpisodeTab(value: string | undefined): EpisodeTab {
  return value === "papers" || value === "handoff" ? value : "dossier";
}

function DossierTab({ text, episode }: { text: string; episode: EpisodeRow }) {
  return (
    <section className="border-b border-line pb-5">
      <div className="flex flex-col gap-3 border-b border-line pb-3 md:flex-row md:items-center md:justify-between">
        <h2 className="text-2xl font-semibold text-ink">Research Dossier</h2>
        <details className="group relative">
          <summary className="cursor-pointer list-none rounded-md border border-line bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-paper">
            Review status
          </summary>
          <div className="absolute right-0 z-20 mt-2 border border-line bg-white p-2 shadow-lg">
            <EpisodeReviewForm episode={episode} compact />
          </div>
        </details>
      </div>
      <MarkdownContent text={text} />
    </section>
  );
}

function PaperReviewPanel({ paper, review }: { paper: PaperRow | null; review: Record<string, unknown> | null }) {
  if (!paper) {
    return <aside className="border-l border-line pl-4 text-sm text-slate-600">No paper selected.</aside>;
  }
  if (!review) {
    return (
      <aside className="border-l border-line pl-4">
        <h2 className="text-lg font-semibold text-ink">Review</h2>
        <p className="mt-3 text-sm text-slate-600">No review record found for {paper.paper_id}.</p>
      </aside>
    );
  }
  return (
    <aside className="border-l border-line pl-4">
      <div className="sticky top-4 max-h-[calc(100vh-2rem)] overflow-auto pr-2">
        <p className="text-xs font-semibold text-slate-500">{paper.paper_id}</p>
        <h2 className="mt-1 text-lg font-semibold text-ink">Review</h2>
        <div className="mt-3 flex flex-wrap gap-2 text-xs font-semibold text-slate-700">
          <span className="rounded-md border border-line px-2 py-1">Research {formatUnknownScore(review.research_score)}</span>
          <span className="rounded-md border border-line px-2 py-1">Podcast {formatUnknownScore(review.podcast_score)}</span>
          <span className="rounded-md border border-line px-2 py-1">Overclaim {formatUnknownScore(review.overclaim_score)}</span>
        </div>
        <ReviewField title="Claim" value={review.one_line_claim} />
        <ReviewField title="What They Tested" value={review.what_they_tested} />
        <ReviewField title="Strongest Point" value={review.strongest_point} />
        <ReviewField title="Weakest Point" value={review.weakest_point} />
        <ReviewField title="Verdict" value={review.verdict} />
        <ReviewList title="Missing Baselines" value={review.missing_baselines} />
        <ReviewList title="Missing Ablations" value={review.missing_ablations} />
        <ReviewList title="Red Flags" value={review.red_flags} tone="coral" />
        <ReviewList title="Positive Signals" value={review.positive_signals} />
      </div>
    </aside>
  );
}

function ReviewField({ title, value }: { title: string; value: unknown }) {
  const text = typeof value === "string" ? value.trim() : "";
  if (!text) return null;
  return (
    <section className="mt-4">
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
      <ul className={`mt-1 list-disc space-y-1 pl-5 text-sm leading-6 ${tone === "coral" ? "text-coral" : "text-slate-700"}`}>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

function formatUnknownScore(value: unknown) {
  return typeof value === "number" ? value.toFixed(1) : "—";
}

function MarkdownPanel({ title, text, priority = false }: { title: string; text: string; priority?: boolean }) {
  return (
    <section className={priority ? "border-b border-line pb-5" : "border border-line bg-white p-4"}>
      <h2 className={priority ? "text-2xl font-semibold text-ink" : "text-lg font-semibold text-ink"}>{title}</h2>
      <MarkdownContent text={text} />
    </section>
  );
}

function MarkdownContent({ text }: { text: string }) {
  return text ? (
    <article className="prose prose-sm prose-slate mt-4 max-w-none leading-6 prose-headings:font-semibold prose-headings:text-ink prose-h1:mt-6 prose-h1:text-xl prose-h1:leading-7 prose-h2:mt-6 prose-h2:text-lg prose-h2:leading-7 prose-h3:text-base prose-p:my-3 prose-p:text-sm prose-p:leading-6 prose-li:my-1 prose-li:text-sm prose-li:leading-6 prose-ul:my-3 prose-ol:my-3 prose-a:text-accent prose-strong:text-ink prose-code:text-coral prose-pre:border prose-pre:border-line prose-pre:bg-paper">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
    </article>
  ) : (
    <p className="mt-3 text-sm text-slate-600">Not generated yet.</p>
  );
}
