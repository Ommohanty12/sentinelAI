"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import { getAdminHealth, getAdminMetrics, getAdminWebhookEvents } from "@/lib/api/admin";
import { ApiClientError } from "@/lib/api/client";
import type { AdminHealth, AdminMetrics, AdminWebhookEvent } from "@/types/api";

export default function AdminDashboardPage() {
  const [metrics, setMetrics] = useState<AdminMetrics | null>(null);
  const [health, setHealth] = useState<AdminHealth | null>(null);
  const [events, setEvents] = useState<AdminWebhookEvent[]>([]);
  const [forbidden, setForbidden] = useState(false);

  useEffect(() => {
    Promise.all([
      getAdminMetrics(),
      getAdminHealth(),
      getAdminWebhookEvents({ pageSize: 20 }),
    ])
      .then(([m, h, ev]) => {
        setMetrics(m);
        setHealth(h);
        setEvents(ev.items);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.status === 403) {
          setForbidden(true);
        }
      });
  }, []);

  if (forbidden) {
    return (
      <main className="studio-spotlight flex min-h-screen items-center justify-center bg-background px-6">
        <div className="max-w-md rounded-2xl border border-red-500/25 bg-card p-8 text-center shadow-elevated">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-red-500/25 bg-red-500/10 text-red-400">
            <ShieldAlert className="h-5 w-5" />
          </span>
          <h1 className="mt-4 text-lg font-semibold text-white">Administrator Access Required</h1>
          <p className="mt-2 text-xs text-muted-foreground">
            Your account does not hold platform administrator privileges.
          </p>
          <Link
            href="/dashboard"
            className="mt-6 inline-block rounded-full bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground"
          >
            Return to Dashboard
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="studio-spotlight min-h-screen bg-background">
      <div className="mx-auto max-w-6xl space-y-6 px-6 py-10">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-white">
              Platform Admin Console
            </h1>
            <p className="mt-1 text-xs text-muted-foreground">
              Aggregate operational metrics and webhook health (private keys and source code are
              never exposed).
            </p>
          </div>
          <Link
            href="/dashboard"
            className="rounded-full border border-border bg-card px-4 py-1.5 text-xs font-medium text-slate-200 transition hover:text-white"
          >
            ← Back to Workspace
          </Link>
        </div>

        {metrics && (
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
              <p className="text-xs font-medium text-muted-foreground">Total Users</p>
              <p className="mt-2 text-2xl font-semibold text-white">{metrics.total_users}</p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {metrics.active_users_30d} active (30d)
              </p>
            </div>
            <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
              <p className="text-xs font-medium text-muted-foreground">Completed Scans</p>
              <p className="mt-2 text-2xl font-semibold text-white">
                {metrics.total_completed_scans}
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {metrics.total_pr_scans} automated PR reviews
              </p>
            </div>
            <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
              <p className="text-xs font-medium text-muted-foreground">
                Total Findings / Failed
              </p>
              <p className="mt-2 text-2xl font-semibold text-white">{metrics.total_findings}</p>
              <p className="mt-1 text-[11px] font-medium text-red-400">
                {metrics.failed_scans} failed scans
              </p>
            </div>
            <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
              <p className="text-xs font-medium text-muted-foreground">System Health</p>
              <p className="mt-2 text-2xl font-semibold text-emerald-400">
                {health?.status ?? "—"}
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                DB {health?.db_latency_ms ?? 0} ms · {health?.pending_jobs ?? 0} pending jobs
              </p>
            </div>
          </section>
        )}

        <section className="overflow-x-auto rounded-2xl border border-border bg-card p-5 shadow-card">
          <h2 className="mb-4 text-sm font-semibold text-white">Recent Webhook Events</h2>
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              <tr>
                <th className="py-2 pr-4">Delivery ID</th>
                <th className="py-2 pr-4">Event</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">Error</th>
                <th className="py-2">Received</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/70">
              {events.map((ev) => (
                <tr key={ev.id} className="transition hover:bg-white/[0.02]">
                  <td className="py-2.5 pr-4 font-mono text-[11px] text-white">{ev.delivery_id}</td>
                  <td className="py-2.5 pr-4 text-muted-foreground">
                    {ev.event_type} {ev.action ? `(${ev.action})` : ""}
                  </td>
                  <td className="py-2.5 pr-4 font-medium text-slate-200">
                    {ev.processing_status}
                  </td>
                  <td className="py-2.5 pr-4 text-red-400">{ev.error_message ?? "—"}</td>
                  <td className="py-2.5 text-muted-foreground">
                    {new Date(ev.received_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </main>
  );
}
