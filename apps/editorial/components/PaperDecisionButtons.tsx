"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Bookmark, Star, X } from "lucide-react";
import { responseErrorMessage } from "@/lib/http";
import type { PaperRow } from "@/lib/types";

const actions = [
  { status: "starred", label: "Star", activeLabel: "Starred", clearLabel: "Unstar", icon: Star },
  { status: "saved_for_later", label: "Save", activeLabel: "Saved", clearLabel: "Unsave", icon: Bookmark },
  { status: "rejected", label: "Reject", activeLabel: "Rejected", clearLabel: "Unreject", icon: X },
];

export function PaperDecisionButtons({ paper }: { paper: PaperRow }) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  const [error, setError] = useState("");
  const serverStatus = paper.editorial?.status ?? "new";
  const [optimistic, setOptimistic] = useState<{
    paperId: string;
    nextStatus: string;
    previousStatus: string;
  } | null>(null);
  const currentStatus =
    optimistic?.paperId === paper.paper_id && optimistic.previousStatus === serverStatus
      ? optimistic.nextStatus
      : serverStatus;

  async function save(status: string) {
    setError("");
    setOptimistic({ paperId: paper.paper_id, nextStatus: status, previousStatus: serverStatus });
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
      setOptimistic(null);
      setError(await responseErrorMessage(response, "Unable to save decision"));
      return;
    }
    startTransition(() => router.refresh());
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {actions.map((action) => {
        const Icon = action.icon;
        const isActive = currentStatus === action.status;
        const nextStatus = isActive ? "new" : action.status;
        const label = isActive ? action.activeLabel : action.label;
        const title = isActive ? action.clearLabel : action.label;
        return (
          <button
            key={action.status}
            type="button"
            onClick={() => save(nextStatus)}
            disabled={isPending}
            title={title}
            aria-pressed={isActive}
            className={`inline-flex h-8 items-center gap-1 rounded-md border px-2 text-xs font-semibold disabled:opacity-60 ${
              isActive
                ? "border-accent bg-accent text-white hover:bg-accent/90"
                : "border-line bg-white text-slate-700 hover:bg-paper"
            }`}
          >
            <Icon className="h-3.5 w-3.5" fill={isActive ? "currentColor" : "none"} aria-hidden />
            {label}
          </button>
        );
      })}
      {error ? <span className="text-xs text-coral">{error}</span> : null}
    </div>
  );
}
