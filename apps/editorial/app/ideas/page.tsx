import { ResearchIdeaForm } from "@/components/ResearchIdeaForm";
import { StatusBadge } from "@/components/StatusBadge";
import { getEditorialIndex } from "@/lib/python";

export const dynamic = "force-dynamic";

export default async function IdeasPage() {
  const index = await getEditorialIndex();
  const starredPaperIds = index.papers
    .filter((paper) => paper.editorial?.status === "starred")
    .map((paper) => paper.paper_id);

  return (
    <div className="space-y-6">
      <section className="border-b border-line pb-5">
        <p className="text-sm font-semibold uppercase tracking-wide text-accent">Research planning</p>
        <h1 className="mt-2 text-3xl font-semibold text-ink">Ideas Before Episodes</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
          Collect paper clusters, thesis notes, critique frames, and open questions before promoting an idea into an
          episode run.
        </p>
      </section>

      <ResearchIdeaForm starredPaperIds={starredPaperIds} />

      <section className="grid gap-3">
        {index.research_ideas.length ? (
          index.research_ideas.map((idea) => (
            <article key={idea.idea_id} className="border border-line bg-white p-4">
              <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
                <div>
                  <h2 className="text-lg font-semibold text-ink">{idea.title}</h2>
                  <p className="mt-1 text-xs text-slate-500">{idea.idea_id}</p>
                </div>
                <StatusBadge status={idea.status} />
              </div>
              {idea.notes ? <p className="mt-3 text-sm leading-6 text-slate-700">{idea.notes}</p> : null}
              {idea.paper_ids.length ? (
                <p className="mt-3 text-xs font-semibold text-slate-500">Papers: {idea.paper_ids.join(", ")}</p>
              ) : null}
            </article>
          ))
        ) : (
          <div className="border border-line bg-white p-6 text-sm text-slate-600">
            No research ideas saved yet.
          </div>
        )}
      </section>
    </div>
  );
}
