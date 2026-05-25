import fs from "node:fs/promises";
import path from "node:path";
import Link from "next/link";
import { notFound } from "next/navigation";
import { AlertTriangle, ArrowLeft, CircleX } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { EpisodeReviewForm } from "@/components/EpisodeReviewForm";
import { StatusBadge } from "@/components/StatusBadge";
import { titleCase } from "@/lib/format";
import { getEditorialIndex, repoRoot } from "@/lib/python";

export const dynamic = "force-dynamic";

export default async function EpisodeDetailPage({ params }: { params: Promise<{ date: string; slug: string }> }) {
  const { date, slug } = await params;
  const index = await getEditorialIndex();
  const episode = index.episodes.find((item) => item.date === date && item.slug === slug);
  if (!episode) notFound();

  const dossier = await readTextIfExists(
    path.join(repoRoot, episode.episode_path, "notebooklm_bundle", "research_dossier.md"),
  );
  const handoff = await readTextIfExists(path.join(repoRoot, episode.episode_path, "notebooklm_bundle", "HANDOFF.md"));
  const papers = episode.paper_ids
    .map((paperId) => index.papers.find((paper) => paper.paper_id === paperId))
    .filter(Boolean);
  const errors = episode.audit.errors ?? [];
  const warnings = episode.audit.warnings ?? [];
  const editorialStatus = episode.editorial?.status;

  return (
    <div className="space-y-5">
      <Link href="/" className="inline-flex items-center gap-2 text-sm font-semibold text-accent hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Episodes
      </Link>

      <section className="border-b border-line pb-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-slate-500">{episode.episode_path}</p>
            <h1 className="mt-1 text-3xl font-semibold text-ink">{episode.title}</h1>
            {episode.lead_angle ? (
              <p className="mt-2 text-base font-semibold text-slate-700">{episode.lead_angle}</p>
            ) : null}
            {episode.brief_summary ? (
              <p className="mt-1 text-sm leading-6 text-slate-600">{episode.brief_summary}</p>
            ) : null}
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs font-semibold text-slate-500">
              <span>{episode.paper_count} papers</span>
              <span>{episode.episode_type}</span>
              {editorialStatus && editorialStatus !== "generated" ? <span>{titleCase(editorialStatus)}</span> : null}
            </div>
          </div>
          <div className="flex flex-wrap gap-2 lg:justify-end">
            <HealthSignals errors={errors} warnings={warnings} />
          </div>
        </div>
      </section>

      <MarkdownPanel title="Research Dossier" text={dossier} priority />

      <section className="border border-line bg-white p-4">
        <h2 className="text-base font-semibold">Episode Papers</h2>
        <div className="mt-3 divide-y divide-line">
          {papers.map((paper) =>
            paper ? (
              <div key={paper.paper_id} className="py-3">
                <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
                  <div>
                    <p className="text-sm font-semibold text-ink">{paper.title}</p>
                    <p className="mt-1 text-xs text-slate-500">{paper.paper_id}</p>
                  </div>
                  <StatusBadge status={paper.editorial?.status ?? paper.triage_decision ?? paper.status} />
                </div>
                {paper.review.verdict ? <p className="mt-2 text-sm leading-6 text-slate-700">{paper.review.verdict}</p> : null}
              </div>
            ) : null,
          )}
        </div>
      </section>

      <EpisodeReviewForm episode={episode} />

      <MarkdownPanel title="Handoff" text={handoff} />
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

function MarkdownPanel({ title, text, priority = false }: { title: string; text: string; priority?: boolean }) {
  return (
    <section className={priority ? "border-b border-line pb-5" : "border border-line bg-white p-4"}>
      <h2 className={priority ? "text-xl font-semibold text-ink" : "text-base font-semibold text-ink"}>{title}</h2>
      {text ? (
        <article
          className={`prose prose-slate mt-4 max-w-none prose-headings:text-ink prose-a:text-accent prose-strong:text-ink prose-code:text-coral prose-pre:border prose-pre:border-line prose-pre:bg-paper ${
            priority ? "prose-lg" : ""
          }`}
        >
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
        </article>
      ) : (
        <p className="mt-3 text-sm text-slate-600">Not generated yet.</p>
      )}
    </section>
  );
}
