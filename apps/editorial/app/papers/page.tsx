import Link from "next/link";
import { PaperDecisionButtons } from "@/components/PaperDecisionButtons";
import { score } from "@/lib/format";
import { getEditorialIndex } from "@/lib/python";
import type { EpisodeRow, PaperRow } from "@/lib/types";

export const dynamic = "force-dynamic";

type PapersView = "starred" | "saved" | "rejected";
type PaperStream = "all" | "frontier" | "applied";
type SearchParams = {
  view?: string;
  stream?: string;
};

export default async function PapersPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const params = await searchParams;
  const index = await getEditorialIndex();
  const view = parseView(params.view);
  const stream = parseStream(params.stream);
  const episodeByPath = new Map(index.episodes.map((episode) => [episode.episode_path, episode]));
  const streamPapers = filterPapersByStream(index.papers, stream, episodeByPath);
  const decisionPapers = filterDecisionPapers(streamPapers, view);

  return (
    <div className="space-y-6">
      <section className="border-b border-line pb-5">
        <p className="text-sm font-semibold uppercase tracking-wide text-accent">Papers</p>
        <h1 className="mt-2 text-3xl font-semibold text-ink">Paper Queues</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
          Review the papers you have explicitly starred, saved, or rejected.
        </p>
      </section>

      <PaperTabs view={view} papers={streamPapers} stream={stream} />
      <StreamTabs view={view} stream={stream} />
      <DecisionPaperList view={view} papers={decisionPapers} stream={stream} />
    </div>
  );
}

function PaperTabs({ view, papers, stream }: { view: PapersView; papers: PaperRow[]; stream: PaperStream }) {
  const tabs: Array<{ key: PapersView; label: string; count: number }> = [
    { key: "starred", label: "Starred", count: countByStatus(papers, "starred") },
    { key: "saved", label: "Saved", count: countByStatus(papers, "saved_for_later") },
    { key: "rejected", label: "Rejected", count: countByStatus(papers, "rejected") },
  ];
  return (
    <nav className="flex flex-wrap gap-2 border-b border-line" aria-label="Paper queues">
      {tabs.map((tab) => {
        const isActive = view === tab.key;
        return (
          <Link
            key={tab.key}
            href={papersHref({ view: tab.key, stream })}
            className={`border-b-2 px-3 py-2 text-sm font-semibold ${
              isActive
                ? "border-accent text-accent"
                : "border-transparent text-slate-600 hover:border-line hover:text-ink"
            }`}
          >
            {tab.label}
            <span className="ml-2 text-xs text-slate-500">{tab.count}</span>
          </Link>
        );
      })}
    </nav>
  );
}

function StreamTabs({ view, stream }: { view: PapersView; stream: PaperStream }) {
  const streams: Array<{ key: PaperStream; label: string }> = [
    { key: "all", label: "All streams" },
    { key: "frontier", label: "Frontier" },
    { key: "applied", label: "Applied" },
  ];
  return (
    <nav className="flex flex-wrap gap-2" aria-label="Paper stream">
      {streams.map((item) => {
        const isActive = stream === item.key;
        return (
          <Link
            key={item.key}
            href={papersHref({ view, stream: item.key })}
            className={`rounded-md border px-3 py-2 text-xs font-semibold ${
              isActive ? "border-accent bg-accent text-white" : "border-line bg-white text-slate-700 hover:bg-paper"
            }`}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

function DecisionPaperList({ view, papers, stream }: { view: PapersView; papers: PaperRow[]; stream: PaperStream }) {
  return (
    <section className="border border-line bg-white">
      <div className="border-b border-line px-4 py-3">
        <h2 className="text-xl font-semibold text-ink">{titleForView(view)} Papers</h2>
        <p className="mt-1 text-sm text-slate-600">{queueCountLabel(stream, papers.length)}</p>
      </div>
      <div className="divide-y divide-line px-4">
        {papers.length ? (
          papers.map((paper) => <PaperQueueRow key={paper.paper_id} paper={paper} />)
        ) : (
          <p className="py-5 text-sm text-slate-600">No papers in this queue yet.</p>
        )}
      </div>
    </section>
  );
}

function PaperQueueRow({ paper }: { paper: PaperRow }) {
  const researchScore = paper.review.research_score ?? paper.research_score_estimate;
  const podcastScore = paper.review.podcast_score ?? paper.podcast_score_estimate;
  const status = paper.editorial?.status ?? paper.triage_decision ?? paper.status;
  const summary = paper.review.verdict || paper.triage_rationale;
  return (
    <article className="py-4">
      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="min-w-0">
          <h3 className="text-base font-semibold leading-6 text-ink">{paper.title}</h3>
          <p className="mt-1 text-xs font-semibold text-slate-500">
            {paper.paper_id}
            {paper.source_types.length ? ` · ${paper.source_types.join(", ")}` : paper.source ? ` · ${paper.source}` : ""}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-start gap-2 text-xs font-semibold text-slate-700">
          <span className="rounded-md border border-line px-2 py-1">Research {score(researchScore)}</span>
          <span className="rounded-md border border-line px-2 py-1">Podcast {score(podcastScore)}</span>
          {status ? <span className="rounded-md bg-paper px-2 py-1 text-slate-600">{status.replaceAll("_", " ")}</span> : null}
        </div>
      </div>
      {summary ? <p className="mt-2 line-clamp-3 max-w-6xl text-sm leading-6 text-slate-700">{summary}</p> : null}
      <div className="mt-3 flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        {paper.episode_usage.length ? (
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
        ) : (
          <span />
        )}
        <PaperDecisionButtons paper={paper} />
      </div>
    </article>
  );
}

function filterDecisionPapers(papers: PaperRow[], view: PapersView) {
  const filtered =
    view === "starred"
      ? papers.filter((paper) => paper.editorial?.status === "starred")
      : view === "saved"
        ? papers.filter((paper) => paper.editorial?.status === "saved_for_later")
        : papers.filter((paper) => paper.editorial?.status === "rejected");
  return [...filtered].sort((a, b) => {
    const aScore = a.review.podcast_score ?? a.podcast_score_estimate ?? 0;
    const bScore = b.review.podcast_score ?? b.podcast_score_estimate ?? 0;
    return bScore - aScore;
  });
}

function countByStatus(papers: PaperRow[], status: string) {
  return papers.filter((paper) => paper.editorial?.status === status).length;
}

function parseView(value: string | undefined): PapersView {
  return value === "saved" || value === "rejected" ? value : "starred";
}

function parseStream(value: string | undefined): PaperStream {
  return value === "frontier" || value === "applied" ? value : "all";
}

function titleForView(view: PapersView) {
  return view.charAt(0).toUpperCase() + view.slice(1);
}

function streamLabel(stream: PaperStream) {
  if (stream === "frontier") return "Frontier";
  if (stream === "applied") return "Applied";
  return "All";
}

function queueCountLabel(stream: PaperStream, paperCount: number) {
  if (stream === "all") return `${paperCount} papers`;
  return `${paperCount} ${streamLabel(stream).toLowerCase()} papers`;
}

function episodeStream(episode: EpisodeRow): "frontier" | "applied" | "other" {
  if (episode.episode_type.includes("frontier")) return "frontier";
  if (episode.episode_type.includes("applied")) return "applied";
  return "other";
}

function filterPapersByStream(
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

function papersHref({ view, stream }: { view: PapersView; stream: PaperStream }) {
  const params = new URLSearchParams({ view });
  if (stream !== "all") params.set("stream", stream);
  return `/papers?${params.toString()}`;
}

function episodePathToHref(episodePath: string) {
  const match = /^episodes\/([^/]+)\/([^/]+)$/.exec(episodePath);
  return match ? `/episodes/${match[1]}/${match[2]}` : "";
}
