"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Archive, Bookmark, Star, X } from "lucide-react";
import type { PaperRow } from "@/lib/types";

const actions = [
  { status: "starred", label: "Star", icon: Star },
  { status: "saved_for_later", label: "Save", icon: Bookmark },
  { status: "rejected", label: "Reject", icon: X },
  { status: "archived", label: "Archive", icon: Archive },
].filter((item) => item.status !== "archived");

export function PaperDecisionButtons({ paper }: { paper: PaperRow }) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  const [error, setError] = useState("");

  async function save(status: string) {
    setError("");
    const response = await fetch("/api/paper-decisions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        paper_id: paper.paper_id,
        status,
        notes: paper.editorial?.notes ?? "",
        tags: paper.editorial?.tags ?? [],
      }),
    });
    if (!response.ok) {
      const body = await response.json();
      setError(body.error ?? "Unable to save decision");
      return;
    }
    startTransition(() => router.refresh());
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {actions.map((action) => {
        const Icon = action.icon;
        return (
          <button
            key={action.status}
            type="button"
            onClick={() => save(action.status)}
            disabled={isPending}
            title={action.label}
            className="inline-flex h-8 items-center gap-1 rounded-md border border-line bg-white px-2 text-xs font-semibold text-slate-700 hover:bg-paper disabled:opacity-60"
          >
            <Icon className="h-3.5 w-3.5" aria-hidden />
            {action.label}
          </button>
        );
      })}
      {error ? <span className="text-xs text-coral">{error}</span> : null}
    </div>
  );
}

