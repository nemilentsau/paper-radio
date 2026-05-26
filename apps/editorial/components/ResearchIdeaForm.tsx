"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Lightbulb, Save } from "lucide-react";
import { responseErrorMessage } from "@/lib/http";

export function ResearchIdeaForm({ starredPaperIds }: { starredPaperIds: string[] }) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  const [title, setTitle] = useState("");
  const [notes, setNotes] = useState("");
  const [paperIds, setPaperIds] = useState(starredPaperIds.join(", "));
  const [error, setError] = useState("");

  async function save() {
    setError("");
    const ideaId = title
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/(^-|-$)/g, "");
    const response = await fetch("/api/research-ideas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        idea_id: ideaId,
        title,
        status: "seed",
        notes,
        paper_ids: paperIds.split(",").map((item) => item.trim()).filter(Boolean),
        tags: [],
      }),
    });
    if (!response.ok) {
      setError(await responseErrorMessage(response, "Unable to save idea"));
      return;
    }
    setTitle("");
    setNotes("");
    startTransition(() => router.refresh());
  }

  return (
    <section className="border border-line bg-white p-4">
      <h2 className="flex items-center gap-2 text-base font-semibold">
        <Lightbulb className="h-4 w-4 text-accent" aria-hidden />
        New Research Idea
      </h2>
      <div className="mt-3 grid gap-3">
        <input
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          className="rounded-md border-line text-sm"
          placeholder="Working title"
        />
        <textarea
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          className="rounded-md border-line text-sm"
          rows={4}
          placeholder="Thesis, open questions, critique angle"
        />
        <input
          value={paperIds}
          onChange={(event) => setPaperIds(event.target.value)}
          className="rounded-md border-line text-sm"
          placeholder="Comma-separated paper IDs"
        />
        <button
          type="button"
          onClick={save}
          disabled={isPending || !title.trim()}
          className="inline-flex w-fit items-center gap-2 rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent/90 disabled:opacity-60"
        >
          <Save className="h-4 w-4" aria-hidden />
          Save idea
        </button>
        {error ? <p className="text-sm text-coral">{error}</p> : null}
      </div>
    </section>
  );
}
