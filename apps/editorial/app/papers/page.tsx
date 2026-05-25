import Link from "next/link";
import { CalendarDays, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { PaperCard } from "@/components/PaperCard";
import { getEditorialIndex } from "@/lib/python";
import type { EpisodeRow, PaperRow } from "@/lib/types";

export const dynamic = "force-dynamic";

type PapersView = "calendar" | "starred" | "saved" | "rejected" | "all";
type SearchParams = {
  view?: string;
  date?: string;
  month?: string;
};

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default async function PapersPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const params = await searchParams;
  const index = await getEditorialIndex();
  const view = parseView(params.view);
  const fallbackDate = latestEpisodeDate(index.episodes) ?? localDateString(new Date());
  const selectedDate = validDate(params.date) ?? fallbackDate;
  const monthAnchor = validMonth(params.month) ?? selectedDate.slice(0, 7);
  const episodesByDate = groupEpisodesByDate(index.episodes);
  const paperById = new Map(index.papers.map((paper) => [paper.paper_id, paper]));
  const selectedEpisodes = episodesByDate.get(selectedDate) ?? [];
  const selectedEpisodeGroups = selectedEpisodes.map((episode) => ({
    episode,
    papers: episode.paper_ids.map((paperId) => paperById.get(paperId)).filter(Boolean) as PaperRow[],
  }));
  const decisionPapers = filterDecisionPapers(index.papers, view);

  return (
    <div className="space-y-6">
      <section className="border-b border-line pb-5">
        <p className="text-sm font-semibold uppercase tracking-wide text-accent">Papers</p>
        <div className="mt-2 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="text-3xl font-semibold text-ink">Paper Calendar</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
              Browse papers by the episode day that used them, or switch to human decision queues.
            </p>
          </div>
          <DateSearch selectedDate={selectedDate} view={view} />
        </div>
      </section>

      <PaperTabs view={view} papers={index.papers} selectedDate={selectedDate} monthAnchor={monthAnchor} />

      {view === "calendar" ? (
        <div className="grid gap-5 xl:grid-cols-[minmax(620px,0.9fr)_1.1fr]">
          <CalendarPanel
            monthAnchor={monthAnchor}
            selectedDate={selectedDate}
            episodesByDate={episodesByDate}
          />
          <DailyPaperBreakdown date={selectedDate} groups={selectedEpisodeGroups} />
        </div>
      ) : (
        <DecisionPaperList view={view} papers={decisionPapers} />
      )}
    </div>
  );
}

function PaperTabs({
  view,
  papers,
  selectedDate,
  monthAnchor,
}: {
  view: PapersView;
  papers: PaperRow[];
  selectedDate: string;
  monthAnchor: string;
}) {
  const tabs: Array<{ key: PapersView; label: string; count?: number }> = [
    { key: "calendar", label: "Calendar" },
    { key: "starred", label: "Starred", count: countByStatus(papers, "starred") },
    { key: "saved", label: "Saved", count: countByStatus(papers, "saved_for_later") },
    { key: "rejected", label: "Rejected", count: countByStatus(papers, "rejected") },
    { key: "all", label: "All", count: papers.length },
  ];
  return (
    <nav className="flex flex-wrap gap-2 border-b border-line" aria-label="Paper views">
      {tabs.map((tab) => {
        const isActive = view === tab.key;
        return (
          <Link
            key={tab.key}
            href={`/papers?view=${tab.key}&month=${monthAnchor}&date=${selectedDate}`}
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

function CalendarPanel({
  monthAnchor,
  selectedDate,
  episodesByDate,
}: {
  monthAnchor: string;
  selectedDate: string;
  episodesByDate: Map<string, EpisodeRow[]>;
}) {
  const previousMonth = shiftMonth(monthAnchor, -1);
  const nextMonth = shiftMonth(monthAnchor, 1);
  const days = calendarDays(monthAnchor);

  return (
    <section className="border border-line bg-white">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-ink">
          <CalendarDays className="h-5 w-5 text-accent" aria-hidden />
          {formatMonth(monthAnchor)}
        </h2>
        <div className="flex items-center gap-2">
          <Link
            href={`/papers?view=calendar&month=${previousMonth}&date=${previousMonth}-01`}
            className="inline-flex h-8 items-center gap-1 rounded-md border border-line bg-white px-2 text-xs font-semibold text-slate-700 hover:bg-paper"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
            Previous
          </Link>
          <Link
            href={`/papers?view=calendar&month=${nextMonth}&date=${nextMonth}-01`}
            className="inline-flex h-8 items-center gap-1 rounded-md border border-line bg-white px-2 text-xs font-semibold text-slate-700 hover:bg-paper"
          >
            Next
            <ChevronRight className="h-4 w-4" aria-hidden />
          </Link>
        </div>
      </div>
      <div className="grid grid-cols-7 border-b border-line bg-paper text-xs font-semibold uppercase text-slate-600">
        {WEEKDAYS.map((weekday) => (
          <div key={weekday} className="px-2 py-2">
            {weekday}
          </div>
        ))}
      </div>
      <div className="grid grid-cols-7">
        {days.map((day) => {
          const episodes = episodesByDate.get(day.date) ?? [];
          const paperCount = episodes.reduce((total, episode) => total + episode.paper_count, 0);
          return (
            <Link
              key={day.date}
              href={`/papers?view=calendar&month=${day.date.slice(0, 7)}&date=${day.date}`}
              className={`min-h-24 border-b border-r border-line p-2 text-left hover:bg-paper ${
                day.inMonth ? "bg-white" : "bg-paper/60 text-slate-400"
              } ${selectedDate === day.date ? "ring-2 ring-inset ring-accent" : ""}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold">{Number(day.date.slice(8, 10))}</span>
                {paperCount ? <span className="text-xs font-semibold text-olive">{paperCount}</span> : null}
              </div>
              {episodes.length ? (
                <div className="mt-2 space-y-1">
                  {episodes.slice(0, 2).map((episode) => (
                    <p key={episode.episode_path} className="truncate text-xs font-semibold text-slate-700">
                      {episode.title}
                    </p>
                  ))}
                </div>
              ) : null}
            </Link>
          );
        })}
      </div>
    </section>
  );
}

function DailyPaperBreakdown({
  date,
  groups,
}: {
  date: string;
  groups: Array<{ episode: EpisodeRow; papers: PaperRow[] }>;
}) {
  return (
    <section className="border border-line bg-white p-4">
      <div className="border-b border-line pb-3">
        <h2 className="text-xl font-semibold text-ink">{formatLongDate(date)}</h2>
        <p className="mt-1 text-sm text-slate-600">
          {groups.length ? `${groups.length} episode${groups.length === 1 ? "" : "s"} on this day` : "No episodes on this day"}
        </p>
      </div>
      <div className="divide-y divide-line">
        {groups.map(({ episode, papers }) => (
          <section key={episode.episode_path} className="py-4">
            <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
              <div>
                <Link
                  href={`/episodes/${episode.date}/${episode.slug}`}
                  className="text-lg font-semibold text-ink hover:text-accent"
                >
                  {episode.title}
                </Link>
                <p className="mt-1 text-sm leading-6 text-slate-600">{episode.lead_angle || episode.brief_summary}</p>
              </div>
              <Link
                href={`/episodes/${episode.date}/${episode.slug}?tab=papers`}
                className="shrink-0 rounded-md border border-line px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-paper"
              >
                Open papers
              </Link>
            </div>
            <div className="mt-2">
              {papers.map((paper) => (
                <PaperCard key={paper.paper_id} paper={paper} showUsage={false} />
              ))}
            </div>
          </section>
        ))}
      </div>
    </section>
  );
}

function DecisionPaperList({ view, papers }: { view: PapersView; papers: PaperRow[] }) {
  return (
    <section className="border border-line bg-white p-4">
      <div className="border-b border-line pb-3">
        <h2 className="text-xl font-semibold text-ink">{view === "all" ? "All Papers" : `${titleForView(view)} Papers`}</h2>
        <p className="mt-1 text-sm text-slate-600">{papers.length} papers</p>
      </div>
      <div>
        {papers.length ? (
          papers.map((paper) => <PaperCard key={paper.paper_id} paper={paper} />)
        ) : (
          <p className="py-5 text-sm text-slate-600">No papers in this queue yet.</p>
        )}
      </div>
    </section>
  );
}

function DateSearch({ selectedDate, view }: { selectedDate: string; view: PapersView }) {
  return (
    <form className="flex flex-wrap items-center gap-2" action="/papers">
      <input type="hidden" name="view" value={view} />
      <label htmlFor="paper-date" className="sr-only">
        Search paper date
      </label>
      <input
        id="paper-date"
        name="date"
        type="date"
        defaultValue={selectedDate}
        className="h-10 rounded-md border-line bg-white text-sm"
      />
      <button
        type="submit"
        className="inline-flex h-10 items-center gap-2 rounded-md bg-accent px-4 text-sm font-semibold text-white hover:bg-accent/90"
      >
        <Search className="h-4 w-4" aria-hidden />
        Go
      </button>
    </form>
  );
}

function filterDecisionPapers(papers: PaperRow[], view: PapersView) {
  const filtered =
    view === "starred"
      ? papers.filter((paper) => paper.editorial?.status === "starred")
      : view === "saved"
        ? papers.filter((paper) => paper.editorial?.status === "saved_for_later")
        : view === "rejected"
          ? papers.filter((paper) => paper.editorial?.status === "rejected")
          : papers;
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
  return value === "starred" || value === "saved" || value === "rejected" || value === "all" ? value : "calendar";
}

function titleForView(view: PapersView) {
  return view.charAt(0).toUpperCase() + view.slice(1);
}

function groupEpisodesByDate(episodes: EpisodeRow[]) {
  const groups = new Map<string, EpisodeRow[]>();
  for (const episode of episodes) {
    const rows = groups.get(episode.date) ?? [];
    rows.push(episode);
    groups.set(episode.date, rows);
  }
  return groups;
}

function latestEpisodeDate(episodes: EpisodeRow[]) {
  return episodes.map((episode) => episode.date).sort().at(-1) ?? null;
}

function calendarDays(monthAnchor: string) {
  const [year, month] = monthAnchor.split("-").map(Number);
  const first = new Date(Date.UTC(year, month - 1, 1));
  const startOffset = (first.getUTCDay() + 6) % 7;
  const start = new Date(first);
  start.setUTCDate(first.getUTCDate() - startOffset);
  return Array.from({ length: 42 }, (_, index) => {
    const current = new Date(start);
    current.setUTCDate(start.getUTCDate() + index);
    return {
      date: localDateString(current),
      inMonth: current.getUTCMonth() === month - 1,
    };
  });
}

function validDate(value: string | undefined) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isNaN(date.valueOf()) ? null : value;
}

function validMonth(value: string | undefined) {
  if (!value || !/^\d{4}-\d{2}$/.test(value)) return null;
  const date = new Date(`${value}-01T00:00:00Z`);
  return Number.isNaN(date.valueOf()) ? null : value;
}

function shiftMonth(monthAnchor: string, offset: number) {
  const [year, month] = monthAnchor.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1 + offset, 1));
  return localDateString(date).slice(0, 7);
}

function localDateString(date: Date) {
  return date.toISOString().slice(0, 10);
}

function formatMonth(monthAnchor: string) {
  return new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric", timeZone: "UTC" }).format(
    new Date(`${monthAnchor}-01T00:00:00Z`),
  );
}

function formatLongDate(date: string) {
  return new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${date}T00:00:00Z`));
}

