"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { LogOut, Menu, ShieldAlert, X } from "lucide-react";
import { createClient } from "@/lib/supabase/client";

const MOBILE_NAV = [
  { href: "/dashboard", label: "Overview" },
  { href: "/repositories", label: "Repositories" },
  { href: "/scans", label: "PR Scan History" },
  { href: "/analytics", label: "Security Analytics" },
  { href: "/audit-logs", label: "Audit Logs" },
  { href: "/settings", label: "Settings" },
];

export function DashboardHeader({
  userEmail,
  isAdmin,
}: {
  userEmail: string | null;
  isAdmin?: boolean;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  async function handleLogout() {
    const supabase = createClient();
    await supabase.auth.signOut();
    router.push("/login");
    router.refresh();
  }

  return (
    <>
      <header className="flex h-16 items-center justify-between border-b border-border bg-background/85 px-4 backdrop-blur-md sm:px-6">
        <div className="flex items-center gap-3">
          <button
            type="button"
            aria-label="Toggle navigation menu"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="rounded-lg border border-border bg-card p-2 text-slate-200 lg:hidden"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
          <div>
            <p className="text-xs font-semibold text-white sm:text-sm">
              {userEmail ? userEmail : "Workspace"}
            </p>
            <p className="text-[11px] text-muted-foreground">Security Workspace</p>
          </div>
        </div>
        <div className="flex items-center gap-2.5">
          {isAdmin && (
            <Link
              href="/admin"
              className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.06] px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-white/[0.12]"
            >
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>Admin</span>
            </Link>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-slate-300 transition hover:border-white/20 hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Sign Out</span>
          </button>
        </div>
      </header>

      {mobileOpen && (
        <nav className="border-b border-border bg-surface px-4 py-3 lg:hidden">
          <div className="grid grid-cols-2 gap-2">
            {MOBILE_NAV.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`rounded-xl border px-3 py-2 text-xs font-medium ${
                    active
                      ? "border-white/15 bg-white/[0.08] text-white"
                      : "border-border bg-card text-muted-foreground"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>
        </nav>
      )}
    </>
  );
}
