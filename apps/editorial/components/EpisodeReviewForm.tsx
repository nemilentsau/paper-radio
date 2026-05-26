"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Save } from "lucide-react";
import { responseErrorMessage } from "@/lib/http";
import type { EpisodeRow } from "@/lib/types";

const statuses = ["generated", "needs_review", "needs_revision", "approved", "ready_for_notebooklm", "archived"];

export function EpisodeReviewForm({ episode, compact = false }: { episode: EpisodeRow; compact?: boolean }) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  const [status, setStatus] = useState(episode.editorial?.status ?? "needs_review");
  const [notes, setNotes] = useState(episode.editorial?.notes ?? "");
  const [error, setError] = useState("");

  async function save() {
    setError("");
    const response = await fetch("/api/episode-reviews", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ episode_path: episode.episode_path, status, notes }),
    });
    if (!response.ok) {
      setError(await responseErrorMessage(response, "Unable to save review"));
      return;
    }
    startTransition(() => router.refresh());
  }

  return (
    <section className={compact ? "" : "border-t border-line pt-5"}>
      {compact ? null : <h2 className="text-base font-semibold">Human Review</h2>}
      <div className={compact ? "flex items-center gap-2" : "mt-3 grid gap-3 md:grid-cols-[220px_1fr_auto]"}>
        <select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className={compact ? "h-9 w-40 rounded-md border-line bg-white text-sm" : "rounded-md border-line bg-white text-sm"}
        >
          {statuses.map((item) => (
            <option key={item} value={item}>
              {item.replaceAll("_", " ")}
            </option>
          ))}
        </select>
        {compact ? (
          <input
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            className="h-9 w-64 rounded-md border-line bg-white text-sm"
            placeholder="Notes"
          />
        ) : (
          <textarea
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            rows={3}
            className="rounded-md border-line bg-white text-sm"
            placeholder="Editorial notes"
          />
        )}
        <button
          type="button"
          onClick={save}
          disabled={isPending}
          aria-label="Save review status"
          className={
            compact
              ? "inline-flex h-9 w-9 items-center justify-center rounded-md bg-accent text-white hover:bg-accent/90 disabled:opacity-60"
              : "inline-flex h-10 items-center justify-center gap-2 rounded-md bg-accent px-4 text-sm font-semibold text-white hover:bg-accent/90 disabled:opacity-60"
          }
        >
          <Save className="h-4 w-4" aria-hidden />
          {compact ? null : "Save"}
        </button>
      </div>
      {error ? <p className="mt-2 text-sm text-coral">{error}</p> : null}
    </section>
  );
}
