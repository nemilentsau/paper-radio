import { statusTone, titleCase } from "@/lib/format";

export function StatusBadge({ status, hasErrors = false }: { status?: string; hasErrors?: boolean }) {
  const label = titleCase(status || (hasErrors ? "error" : "generated"));
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-1 text-xs font-semibold ${statusTone(status, hasErrors)}`}>
      {label}
    </span>
  );
}

