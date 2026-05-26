import Link from "next/link";

export type UnderlineTab = {
  key: string;
  label: string;
  href: string;
  active: boolean;
  count?: number;
};

export function UnderlineTabs({ tabs, label }: { tabs: UnderlineTab[]; label: string }) {
  return (
    <nav className="flex flex-wrap gap-2 border-b border-line" aria-label={label}>
      {tabs.map((tab) => (
        <Link
          key={tab.key}
          href={tab.href}
          className={`border-b-2 px-3 py-2 text-sm font-semibold ${
            tab.active
              ? "border-accent text-accent"
              : "border-transparent text-slate-600 hover:border-line hover:text-ink"
          }`}
        >
          {tab.label}
          {typeof tab.count === "number" ? <span className="ml-2 text-xs text-slate-500">{tab.count}</span> : null}
        </Link>
      ))}
    </nav>
  );
}
