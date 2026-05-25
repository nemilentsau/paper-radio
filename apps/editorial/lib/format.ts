export function score(value: number | null | undefined) {
  return typeof value === "number" ? value.toFixed(1) : "—";
}

export function titleCase(value: string | null | undefined) {
  if (!value) return "Unspecified";
  return value
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function statusTone(status: string | undefined, hasErrors = false) {
  if (hasErrors || status === "error" || status === "needs_revision" || status === "rejected") {
    return "border-coral/30 bg-coral/10 text-coral";
  }
  if (status === "ok" || status === "approved" || status === "ready_for_notebooklm" || status === "starred") {
    return "border-accent/30 bg-accent/10 text-accent";
  }
  if (status === "saved_for_later" || status === "collecting_papers" || status === "shaping_angle") {
    return "border-olive/30 bg-olive/10 text-olive";
  }
  return "border-slate-300 bg-slate-100 text-slate-700";
}

