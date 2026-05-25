import type { Metadata } from "next";
import Link from "next/link";
import { ClipboardCheck, Lightbulb, Newspaper, Radio } from "lucide-react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Paper Radio Editorial",
  description: "Local human-in-the-loop console for Paper Radio",
};

const navItems = [
  { href: "/", label: "Episodes", icon: Radio },
  { href: "/papers", label: "Papers", icon: Newspaper },
  { href: "/ideas", label: "Ideas", icon: Lightbulb },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="min-h-screen">
          <header className="border-b border-line bg-white">
            <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
              <Link href="/" className="flex items-center gap-2 text-lg font-semibold text-ink">
                <ClipboardCheck className="h-5 w-5 text-accent" aria-hidden />
                Paper Radio Editorial
              </Link>
              <nav className="flex items-center gap-1" aria-label="Main navigation">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className="flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium text-slate-700 hover:bg-paper"
                    >
                      <Icon className="h-4 w-4" aria-hidden />
                      {item.label}
                    </Link>
                  );
                })}
              </nav>
            </div>
          </header>
          <main className="mx-auto max-w-7xl px-5 py-6">{children}</main>
        </div>
      </body>
    </html>
  );
}

