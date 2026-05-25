import Link from "next/link";
import { CalendarDays, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { getEditorialIndex } from "@/lib/python";
import type { EpisodeRow } from "@/lib/types";

export const dynamic = "force-dynamic";

type SearchParams = {
  date?: string;
  month?: string;
};

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default async function EpisodesPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const params = await searchParams;
  const index = await getEditorialIndex();
  const today = localDateString(new Date());
  const selectedDate = validDate(params.date) ?? today;
  const monthAnchor = validMonth(params.month) ?? selectedDate.slice(0, 7);
  const days = calendarDays(monthAnchor);
  const episodesByDate = groupEpisodesByDate(index.episodes);
  const todayEpisodes = episodesByDate.get(today) ?? [];

  return (
    <div className="space-y-6">
      <section className="border-b border-line pb-5">
        <p className="text-sm font-semibold uppercase tracking-wide text-accent">Editorial calendar</p>
        <div className="mt-2 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="text-3xl font-semibold text-ink">Episodes By Day</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
              Pick a date, scan production coverage, and open the episode bundle from the calendar itself.
            </p>
          </div>
          <DateSearch selectedDate={selectedDate} />
        </div>
      </section>

      <section aria-labelledby="today-heading">
        <div className="mb-3 flex items-center justify-between">
          <h2 id="today-heading" className="text-lg font-semibold text-ink">
            Today
          </h2>
          <span className="text-sm text-slate-500">{formatLongDate(today)}</span>
        </div>
        {todayEpisodes.length ? (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {todayEpisodes.map((episode) => (
              <EpisodeCard key={episode.episode_path} episode={episode} />
            ))}
          </div>
        ) : (
          <div className="border border-line bg-white px-4 py-5 text-sm text-slate-600">
            No episodes are currently available for today.
          </div>
        )}
      </section>

      <section className="border border-line bg-white" aria-labelledby="calendar-heading">
        <CalendarHeader monthAnchor={monthAnchor} selectedDate={selectedDate} />
        <div className="overflow-x-auto">
          <div className="min-w-[980px]">
            <div className="grid grid-cols-7 border-b border-line bg-paper text-xs font-semibold uppercase text-slate-600">
              {WEEKDAYS.map((weekday) => (
                <div key={weekday} className="px-3 py-2">
                  {weekday}
                </div>
              ))}
            </div>
            <div className="grid grid-cols-7">
              {days.map((day) => (
                <CalendarCell
                  key={day.date}
                  date={day.date}
                  inMonth={day.inMonth}
                  isToday={day.date === today}
                  isSelected={day.date === selectedDate}
                  episodes={episodesByDate.get(day.date) ?? []}
                />
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

function DateSearch({ selectedDate }: { selectedDate: string }) {
  return (
    <form className="flex flex-wrap items-center gap-2" action="/">
      <label htmlFor="date" className="sr-only">
        Search by date
      </label>
      <input
        id="date"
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

function CalendarHeader({ monthAnchor, selectedDate }: { monthAnchor: string; selectedDate: string }) {
  const previousMonth = shiftMonth(monthAnchor, -1);
  const nextMonth = shiftMonth(monthAnchor, 1);

  return (
    <div className="flex flex-col gap-3 border-b border-line px-4 py-4 md:flex-row md:items-center md:justify-between">
      <div>
        <h2 id="calendar-heading" className="flex items-center gap-2 text-xl font-semibold text-ink">
          <CalendarDays className="h-5 w-5 text-accent" aria-hidden />
          {formatMonth(monthAnchor)}
        </h2>
        <p className="mt-1 text-sm text-slate-600">Selected date: {formatLongDate(selectedDate)}</p>
      </div>
      <div className="flex items-center gap-2">
        <Link
          href={`/?month=${previousMonth}&date=${previousMonth}-01`}
          className="inline-flex h-9 items-center gap-1 rounded-md border border-line bg-white px-3 text-sm font-semibold text-slate-700 hover:bg-paper"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden />
          Previous
        </Link>
        <Link
          href={`/?month=${nextMonth}&date=${nextMonth}-01`}
          className="inline-flex h-9 items-center gap-1 rounded-md border border-line bg-white px-3 text-sm font-semibold text-slate-700 hover:bg-paper"
        >
          Next
          <ChevronRight className="h-4 w-4" aria-hidden />
        </Link>
      </div>
    </div>
  );
}

function CalendarCell({
  date,
  inMonth,
  isToday,
  isSelected,
  episodes,
}: {
  date: string;
  inMonth: boolean;
  isToday: boolean;
  isSelected: boolean;
  episodes: EpisodeRow[];
}) {
  const visibleEpisodes = episodes.slice(0, 3);

  return (
    <div
      className={`min-h-36 border-b border-r border-line p-2 ${
        inMonth ? "bg-white" : "bg-paper/60 text-slate-400"
      } ${isSelected ? "ring-2 ring-inset ring-accent" : ""}`}
    >
      <div className="flex items-center justify-between gap-2">
        <Link
          href={`/?month=${date.slice(0, 7)}&date=${date}`}
          className={`inline-flex h-7 min-w-7 items-center justify-center rounded-md px-2 text-sm font-semibold ${
            isToday ? "bg-accent text-white" : "text-slate-800 hover:bg-paper"
          }`}
        >
          {Number(date.slice(8, 10))}
        </Link>
        {episodes.length ? (
          <span className="rounded-md bg-olive/10 px-2 py-1 text-xs font-semibold text-olive">
            {episodes.length}
          </span>
        ) : null}
      </div>
      {visibleEpisodes.length ? (
        <div className="mt-2 space-y-2">
          {visibleEpisodes.map((episode) => (
            <Link
              key={episode.episode_path}
              href={`/episodes/${episode.date}/${episode.slug}`}
              className="block rounded-md border border-line bg-paper px-2 py-2 text-xs leading-5 text-ink hover:border-accent"
            >
              <span className="font-semibold">{episode.title}</span>
              <span className="mt-1 block text-slate-600">{episode.lead_angle || episode.episode_type}</span>
            </Link>
          ))}
          {episodes.length > visibleEpisodes.length ? (
            <p className="text-xs font-semibold text-slate-500">+{episodes.length - visibleEpisodes.length} more</p>
          ) : null}
        </div>
      ) : (
        <p className="mt-3 text-xs text-slate-400">No episodes</p>
      )}
    </div>
  );
}

function EpisodeCard({ episode }: { episode: EpisodeRow }) {
  return (
    <Link
      href={`/episodes/${episode.date}/${episode.slug}`}
      className="border border-line bg-white p-4 hover:bg-paper/70"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold text-ink">{episode.title}</h3>
          <p className="mt-1 text-xs text-slate-500">
            {episode.paper_count} papers · {episode.episode_type}
          </p>
        </div>
        <StatusBadge status={episode.editorial?.status ?? episode.audit.status ?? "generated"} />
      </div>
      <p className="mt-3 text-sm leading-6 text-slate-700">{episode.lead_angle || episode.brief_summary}</p>
    </Link>
  );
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
