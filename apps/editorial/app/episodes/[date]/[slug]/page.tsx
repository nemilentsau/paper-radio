import fs from "node:fs/promises";
import path from "node:path";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, FileCheck2 } from "lucide-react";
import { EpisodeReviewForm } from "@/components/EpisodeReviewForm";
import { StatusBadge } from "@/components/StatusBadge";
import { getEditorialIndex, repoRoot } from "@/lib/python";

export const dynamic = "force-dynamic";

export default async function EpisodeDetailPage({ params }: { params: Promise<{ date: string; slug: string }> }) {
  const { date, slug } = await params;
  const index = await getEditorialIndex();
  const episode = index.episodes.find((item) => item.date === date && item.slug === slug);
  if (!episode) notFound();

  const dossier = await readTextIfExists(path.join(repoRoot, episode.episode_path, "notebooklm_bundle", "research_dossier.md"));
  const handoff = await readTextIfExists(path.join(repoRoot, episode.episode_path, "notebooklm_bundle", "HANDOFF.md"));
  const papers = episode.paper_ids
    .map((paperId) => index.papers.find((paper) => paper.paper_id === paperId))
    .filter(Boolean);

  return (
    <div className="space-y-6">
      <Link href="/" className="inline-flex items-center gap-2 text-sm font-semibold text-accent hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Episodes
      </Link>

      <section className="border-b border-line pb-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <p className="text-sm font-semibold text-slate-500">{episode.episode_path}</p>
            <h1 className="mt-1 text-3xl font-semibold text-ink">{episode.title}</h1>
            <p className="mt-2 max-w-4xl text-sm leading-6 text-slate-700">{episode.brief_summary}</p>
          </div>
          <div className="flex gap-2">
            <StatusBadge status={episode.audit.status} hasErrors={(episode.audit.errors?.length ?? 0) > 0} />
            <StatusBadge status={episode.editorial?.status ?? "generated"} />
          </div>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <InfoBlock title="Lead Angle" body={episode.lead_angle || "No angle generated yet."} />
        <InfoBlock
          title="NotebookLM Bundle"
          body={`${episode.artifacts.research_dossier.exists ? "Dossier present" : "Dossier missing"} · ${
            episode.artifacts.handoff.exists ? "Handoff present" : "Handoff missing"
          }`}
        />
      </section>

      <section className="border border-line bg-white p-4">
        <h2 className="flex items-center gap-2 text-base font-semibold">
          <FileCheck2 className="h-4 w-4 text-accent" aria-hidden />
          Validation
        </h2>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <IssueList title="Errors" items={episode.audit.errors ?? []} empty="No blocking validation errors." />
          <IssueList title="Warnings" items={episode.audit.warnings ?? []} empty="No warnings." />
        </div>
      </section>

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

      <MarkdownPanel title="Research Dossier" text={dossier} />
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

function InfoBlock({ title, body }: { title: string; body: string }) {
  return (
    <div className="border border-line bg-white p-4">
      <h2 className="text-sm font-semibold uppercase text-slate-500">{title}</h2>
      <p className="mt-2 text-sm leading-6 text-slate-700">{body}</p>
    </div>
  );
}

function IssueList({ title, items, empty }: { title: string; items: string[]; empty: string }) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      {items.length ? (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-coral">
          {items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-slate-600">{empty}</p>
      )}
    </div>
  );
}

function MarkdownPanel({ title, text }: { title: string; text: string }) {
  return (
    <section className="border border-line bg-white p-4">
      <h2 className="text-base font-semibold">{title}</h2>
      <pre className="mt-3 max-h-[520px] overflow-auto whitespace-pre-wrap rounded-md bg-paper p-4 text-sm leading-6 text-slate-800">
        {text || "Not generated yet."}
      </pre>
    </section>
  );
}
