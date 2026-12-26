"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Activity,
  ExternalLink,
  FolderGit2,
  GitPullRequest,
  ShieldAlert,
  Timer,
} from "lucide-react";
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { SeverityBadge } from "@/components/shared/severity-badge";
import { StatusBadge } from "@/components/shared/status-badge";
import { getDashboardAnalytics, getDashboardOverview, getRecentActivity } from "@/lib/api/dashboard";
import type { AnalyticsResponse, OverviewKPIs, RecentActivityItem } from "@/types/api";

const SEVERITY_COLORS: Record<string, string> = {
  Critical: "#EF4444",
  High: "#FB923C",
  Medium: "#F59E0B",
  Low: "#60A5FA",
  Info: "#64748B",
};

const TOOLTIP_STYLE = {
  backgroundColor: "#14171D",
  borderColor: "#222630",
  color: "#F4F5F7",
  borderRadius: "12px",
  fontSize: "12px",
};

export default function DashboardOverviewPage() {
  const [overview, setOverview] = useState<OverviewKPIs | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [activity, setActivity] = useState<RecentActivityItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([
      getDashboardOverview("github_pr"),
      getDashboardAnalytics({ scanType: "github_pr" }),
      getRecentActivity(8),
    ])
      .then(([ov, an, act]) => {
        if (!active) return;
        setOverview(ov);
        setAnalytics(an);
        setActivity(act);
      })
      .catch(() => {
        // Empty states handle initial or missing data gracefully
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const kpis = [
    {
      label: "Total PRs Scanned",
      value: overview?.total_prs_scanned ?? 0,
      sub: `${overview?.total_pr_scan_runs ?? 0} total PR scan runs`,
      icon: GitPullRequest,
    },
    {
      label: "Total Vulnerabilities",
      value: overview?.total_vulnerabilities ?? 0,
      sub: "Deduplicated PR findings",
      icon: ShieldAlert,
    },
    {
      label: "Critical Vulnerabilities",
      value: overview?.critical_vulnerabilities ?? 0,
      sub: "Immediate attention",
      icon: Activity,
    },
    {
      label: "Repositories Connected",
      value: overview?.repositories_connected ?? 0,
      sub: `${overview?.total_repositories ?? 0} total linked`,
      icon: FolderGit2,
    },
    {
      label: "Average Scan Latency",
      value:
        overview?.avg_scan_latency_ms !== null && overview?.avg_scan_latency_ms !== undefined
          ? `${Math.round(overview.avg_scan_latency_ms)} ms`
          : "—",
      sub: "Completed scans only",
      icon: Timer,
    },
  ];

  const nonZeroSeverity = (analytics?.severity_distribution ?? []).filter((d) => d.count > 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Security Overview</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            Real-time snapshot of your connected GitHub pull requests.
          </p>
        </div>
        {overview && (!overview.gemini_configured || !overview.github_connected) && (
          <div className="flex flex-wrap gap-2.5">
            {!overview.gemini_configured && (
              <Link
                href="/settings"
                className="rounded-full bg-white px-4 py-2 text-xs font-semibold text-[#0A0B0E] transition hover:bg-zinc-200"
              >
                Add Gemini API Key (With Guide)
              </Link>
            )}
            {!overview.github_connected && (
              <Link
                href="/repositories"
                className="rounded-full border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-medium text-white transition hover:bg-white/[0.12]"
              >
                Connect GitHub App
              </Link>
            )}
          </div>
        )}
      </div>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className="bento-sheen rounded-2xl border border-border bg-card p-5 shadow-card"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">{kpi.label}</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/10 bg-white/[0.04] text-slate-200">
                  <Icon className="h-3.5 w-3.5" />
                </span>
              </div>
              <p className="mt-3 text-2xl font-semibold tracking-tight text-white">
                {loading ? "…" : kpi.value}
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">{kpi.sub}</p>
            </div>
          );
        })}
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
          <h2 className="text-sm font-semibold text-white">
            Vulnerability Severity Distribution
          </h2>
          <div className="mt-4 h-64">
            {nonZeroSeverity.length === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
                No vulnerability findings recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={nonZeroSeverity}
                    dataKey="count"
                    nameKey="severity"
                    innerRadius={56}
                    outerRadius={86}
                    stroke="#14171D"
                    strokeWidth={2}
                  >
                    {nonZeroSeverity.map((entry) => (
                      <Cell
                        key={entry.severity}
                        fill={SEVERITY_COLORS[entry.severity] ?? "#60A5FA"}
                      />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
          <h2 className="text-sm font-semibold text-white">Weekly Scan Activity</h2>
          <div className="mt-4 h-64">
            {(analytics?.weekly_activity.length ?? 0) === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
                No weekly scan activity recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics?.weekly_activity ?? []}>
                  <XAxis dataKey="week_start" stroke="#64748B" fontSize={11} />
                  <YAxis stroke="#64748B" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Bar dataKey="pr_scans" name="GitHub PRs" fill="#60A5FA" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-border bg-card p-5 shadow-card">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Recent PR Activity</h2>
          <Link href="/scans" className="text-xs font-medium text-slate-300 hover:text-white">
            View all scans →
          </Link>
        </div>
        {activity.length === 0 ? (
          <p className="py-8 text-center text-xs text-muted-foreground">
            No pull request scans yet. Connect a GitHub repository and open a pull request to begin.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                <tr>
                  <th className="py-2.5 pr-4">Repository</th>
                  <th className="py-2.5 pr-4">Pull Request</th>
                  <th className="py-2.5 pr-4">Findings</th>
                  <th className="py-2.5 pr-4">Highest Severity</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70">
                {activity.map((item) => (
                  <tr key={item.scan_id} className="transition hover:bg-white/[0.02]">
                    <td className="py-3 pr-4 font-medium text-white">
                      {item.repository_name ?? "GitHub Repository"}
                    </td>
                    <td className="py-3 pr-4 font-mono text-muted-foreground">
                      {item.pr_number ? `PR #${item.pr_number}` : "—"}
                    </td>
                    <td className="py-3 pr-4 font-medium text-slate-200">{item.total_findings}</td>
                    <td className="py-3 pr-4">
                      <SeverityBadge severity={item.highest_severity} />
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={item.scan_status} />
                    </td>
                    <td className="py-3">
                      <div className="flex items-center gap-3">
                        <Link
                          href={`/scans/${item.scan_id}`}
                          className="font-medium text-white hover:underline"
                        >
                          Details
                        </Link>
                        {item.review_url && (
                          <a
                            href={item.review_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-muted-foreground transition hover:text-white"
                          >
                            <span>GitHub</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
