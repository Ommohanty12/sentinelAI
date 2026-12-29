"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Check,
  ExternalLink,
  GitPullRequest,
  Loader2,
  ShieldAlert,
  Sparkles,
  Zap,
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
import { StatusBadge } from "@/components/shared/status-badge";
import { ApiClientError } from "@/lib/api/client";
import { getDashboardAnalytics, getDashboardOverview, getRecentActivity } from "@/lib/api/dashboard";
import { getMyProfile, updateMyProfile } from "@/lib/api/users";
import type { AnalyticsResponse, OverviewKPIs, RecentActivityItem, ReviewMode } from "@/types/api";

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

const REVIEW_MODES: { value: ReviewMode; label: string; description: string }[] = [
  {
    value: "balanced",
    label: "Balanced (Default)",
    description: "High-confidence security flaws and critical correctness bugs.",
  },
  {
    value: "strict_security",
    label: "Strict Security Audit",
    description: "Adversarial OWASP Top 10, auth/IDOR, and trust-boundary audit.",
  },
  {
    value: "performance",
    label: "Performance & Big-O Check",
    description: "Algorithmic complexity, N+1 queries, and blocking I/O checks.",
  },
  {
    value: "clean_code",
    label: "Clean Code & Best Practices",
    description: "Modularity, error handling, race conditions, and maintainability.",
  },
];

function formatLatency(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "—";
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)} s`;
  return `${Math.round(ms)} ms`;
}

export default function DashboardOverviewPage() {
  const [overview, setOverview] = useState<OverviewKPIs | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [activity, setActivity] = useState<RecentActivityItem[]>([]);
  const [reviewMode, setReviewMode] = useState<ReviewMode>("balanced");
  const [savingMode, setSavingMode] = useState(false);
  const [modeSaved, setModeSaved] = useState(false);
  const [modeError, setModeError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoadError(null);
    Promise.all([
      getDashboardOverview("github_pr"),
      getDashboardAnalytics({ scanType: "github_pr" }),
      getRecentActivity(8),
      getMyProfile(),
    ])
      .then(([ov, an, act, profile]) => {
        if (!active) return;
        setOverview(ov);
        setAnalytics(an);
        setActivity(act);
        if (profile.review_mode) {
          setReviewMode(profile.review_mode);
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        setLoadError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load dashboard observability metrics.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleReviewModeChange(nextMode: ReviewMode) {
    const previous = reviewMode;
    setReviewMode(nextMode);
    setModeError(null);
    setModeSaved(false);
    setSavingMode(true);
    try {
      const updated = await updateMyProfile({ review_mode: nextMode });
      setReviewMode(updated.review_mode);
      setModeSaved(true);
      setTimeout(() => setModeSaved(false), 2500);
    } catch (err: unknown) {
      setReviewMode(previous);
      setModeError(
        err instanceof ApiClientError
          ? err.message
          : "Could not update AI review profile. Please try again.",
      );
    } finally {
      setSavingMode(false);
    }
  }

  const summaryCards = [
    {
      label: "Total PRs Reviewed",
      value: overview?.total_prs_scanned ?? 0,
      sub: `${overview?.total_pr_scan_runs ?? 0} total PR scan runs`,
      icon: GitPullRequest,
    },
    {
      label: "Total Issues Caught",
      value: overview?.total_vulnerabilities ?? 0,
      sub: `${overview?.critical_vulnerabilities ?? 0} critical findings`,
      icon: ShieldAlert,
    },
    {
      label: "Estimated Tokens Saved",
      value: (overview?.total_tokens_saved ?? 0).toLocaleString(),
      sub:
        overview?.avg_scan_latency_ms !== null && overview?.avg_scan_latency_ms !== undefined
          ? `Avg review latency ${formatLatency(overview.avg_scan_latency_ms)}`
          : "Via noisy-diff filtering",
      icon: Zap,
    },
  ];

  const activeProfile =
    REVIEW_MODES.find((mode) => mode.value === reviewMode) ?? REVIEW_MODES[0];
  const nonZeroSeverity = (analytics?.severity_distribution ?? []).filter((d) => d.count > 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Security Overview</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            Real-time observability metrics and AI review profile for your GitHub pull requests.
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

      {/* 3 Clean Summary Cards */}
      {loadError && (
        <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-medium text-red-300">
          {loadError}
        </div>
      )}
      <section className="grid gap-4 md:grid-cols-3">
        {summaryCards.map((kpi) => {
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

      {/* AI Review Profile (reviewMode) Selector */}
      <section className="rounded-2xl border border-border bg-card p-5 shadow-card">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-white/[0.04] text-slate-200">
              <Sparkles className="h-4 w-4" />
            </span>
            <div>
              <h2 className="text-sm font-semibold text-white">AI Review Profile</h2>
              <p className="mt-0.5 text-xs text-muted-foreground">{activeProfile.description}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {savingMode && (
              <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Saving…
              </span>
            )}
            {modeSaved && !savingMode && (
              <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400">
                <Check className="h-3.5 w-3.5" />
                Saved
              </span>
            )}
            <select
              aria-label="AI Review Profile"
              value={reviewMode}
              disabled={savingMode}
              onChange={(e) => void handleReviewModeChange(e.target.value as ReviewMode)}
              className="rounded-xl border border-border bg-surface px-3.5 py-2 text-xs font-medium text-white outline-none transition focus:border-white/30 disabled:opacity-50"
            >
              {REVIEW_MODES.map((mode) => (
                <option key={mode.value} value={mode.value} className="bg-[#14171D] text-white">
                  {mode.label}
                </option>
              ))}
            </select>
          </div>
        </div>
        {modeError && <p className="mt-2 text-xs font-medium text-red-400">{modeError}</p>}
      </section>

      {/* Recent PR Reviews Table */}
      <section className="rounded-2xl border border-border bg-card p-5 shadow-card">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Recent PR Reviews</h2>
          <Link href="/scans" className="text-xs font-medium text-slate-300 hover:text-white">
            View all scans →
          </Link>
        </div>
        {activity.length === 0 ? (
          <p className="py-8 text-center text-xs text-muted-foreground">
            No pull request reviews yet. Connect a GitHub repository and open a pull request to
            begin.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                <tr>
                  <th className="py-2.5 pr-4">Repository</th>
                  <th className="py-2.5 pr-4">Pull Request</th>
                  <th className="py-2.5 pr-4">Issues Caught</th>
                  <th className="py-2.5 pr-4">Tokens Saved</th>
                  <th className="py-2.5 pr-4">Latency</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Date</th>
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
                    <td className="py-3 pr-4 font-mono text-slate-300">
                      {item.tokens_saved.toLocaleString()}
                    </td>
                    <td className="py-3 pr-4 font-mono text-muted-foreground">
                      {formatLatency(item.processing_duration_ms)}
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={item.scan_status} />
                    </td>
                    <td className="py-3 pr-4 text-muted-foreground">
                      {new Date(item.created_at).toLocaleDateString()}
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
    </div>
  );
}
