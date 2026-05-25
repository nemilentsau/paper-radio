import Link from "next/link";
import { AlertTriangle, CheckCircle2, FileText } from "lucide-react";
import { getEditorialIndex } from "@/lib/python";
import { StatusBadge } from "@/components/StatusBadge";

export const dynamic = "force-dynamic";

export default async function EpisodesPage() {
  const index = await getEditorialIndex();
  const errors = index.episodes.filter((episode) => episode.audit.status === "error").length;
  const ready = index.episodes.filter((episode) => episode.editorial?.status === "ready_for_notebooklm").length;

  return (
    <div className="space-y-6">
      <section>
        <p className="text-sm font-semibold uppercase tracking-wide text-accent">Human review desk</p>
        <div className="mt-2 flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
          <div>
            <h1 className="text-3xl font-semibold text-ink">Generated Episodes</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
              Review generated episode bundles, inspect readiness, and preserve human editorial decisions separately
              from generated artifacts.
            </p>
          </div>
          <div className="grid grid-cols-3 gap-2 text-sm">
            <Metric label="Episodes" value={index.counts.episodes} />
            <Metric label="Errors" value={errors} />
            <Metric label="Ready" value={ready} />
          </div>
        </div>
      </section>

      <section className="overflow-hidden border border-line bg-white">
        <div className="grid grid-cols-[1.2fr_120px_120px_140px] gap-3 border-b border-line bg-paper px-4 py-3 text-xs font-semibold uppercase text-slate-600">
          <span>Episode</span>
          <span>Audit</span>
          <span>Human</span>
          <span>Artifacts</span>
        </div>
        <div className="divide-y divide-line">
          {index.episodes.map((episode) => {
            const missing = Object.values(episode.artifacts).filter((artifact) => !artifact.exists).length;
            return (
              <Link
                key={episode.episode_path}
                href={`/episodes/${episode.date}/${episode.slug}`}
                className="grid grid-cols-[1.2fr_120px_120px_140px] gap-3 px-4 py-4 hover:bg-paper/70"
              >
                <div>
                  <h2 className="font-semibold text-ink">{episode.title}</h2>
                  <p className="mt-1 text-sm text-slate-600">{episode.lead_angle || episode.episode_type}</p>
                  <p className="mt-1 text-xs text-slate-500">
                    {episode.episode_path} · {episode.paper_count} papers
                  </p>
                </div>
                <div>
                  <StatusBadge status={episode.audit.status} hasErrors={(episode.audit.errors?.length ?? 0) > 0} />
                  {(episode.audit.warnings?.length ?? 0) > 0 ? (
                    <p className="mt-2 flex items-center gap-1 text-xs text-olive">
                      <AlertTriangle className="h-3 w-3" aria-hidden />
                      {episode.audit.warnings?.length} warnings
                    </p>
                  ) : null}
                </div>
                <div>
                  <StatusBadge status={episode.editorial?.status ?? "generated"} />
                </div>
                <div className="text-sm text-slate-700">
                  {missing === 0 ? (
                    <span className="flex items-center gap-1 text-accent">
                      <CheckCircle2 className="h-4 w-4" aria-hidden />
                      Complete
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 text-coral">
                      <FileText className="h-4 w-4" aria-hidden />
                      {missing} missing
                    </span>
                  )}
                </div>
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div className="border border-line bg-white px-3 py-2 text-right">
      <div className="text-lg font-semibold text-ink">{value}</div>
      <div className="text-xs text-slate-500">{label}</div>
    </div>
  );
}
