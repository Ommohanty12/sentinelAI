"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookOpen,
  FileClock,
  FolderGit2,
  History,
  LayoutDashboard,
  Settings,
  Sparkles,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/repositories", label: "Repositories", icon: FolderGit2 },
  { href: "/scans", label: "PR Scan History", icon: History },
  { href: "/analytics", label: "Security Analytics", icon: BarChart3 },
  { href: "/audit-logs", label: "Audit Logs", icon: FileClock },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-64 shrink-0 border-r border-border bg-surface text-foreground lg:flex lg:flex-col">
      <div className="flex h-16 items-center gap-2.5 border-b border-border px-6">
        <Link href="/dashboard" className="flex items-center gap-2.5">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/15 bg-white/[0.06] text-white">
            <Sparkles className="h-3.5 w-3.5" />
          </span>
          <span className="text-[15px] font-semibold tracking-tight text-white">SentinelAI</span>
        </Link>
      </div>

      <nav className="flex-1 space-y-1 p-3.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-xs font-medium transition ${
                active
                  ? "border border-white/10 bg-white/[0.08] font-semibold text-white shadow-sm"
                  : "border border-transparent text-muted-foreground hover:bg-white/[0.04] hover:text-slate-200"
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="space-y-3 border-t border-border p-4">
        <Link
          href="/docs#gemini-guide"
          className="flex items-center gap-2 rounded-xl border border-border bg-card px-3.5 py-2.5 text-xs font-medium text-slate-300 transition hover:border-white/20 hover:text-white"
        >
          <BookOpen className="h-3.5 w-3.5 text-accent" />
          <span>Gemini Key Guide</span>
        </Link>

        <div className="rounded-xl border border-border bg-card px-3.5 py-3 text-[11px] text-muted-foreground">
          <p className="font-semibold text-white">Private Workspace</p>
          <p className="mt-1 leading-relaxed">
            Your API key, repositories, and scan reports remain private to your account.
          </p>
        </div>
      </div>
    </aside>
  );
}
