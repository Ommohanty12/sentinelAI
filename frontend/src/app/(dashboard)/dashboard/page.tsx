"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Check,
  CheckCircle2,
  Cpu,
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

const CATEGORY_BADGE_STYLES: Record<string, string> = {
  Security: "border-red-500/30 bg-red-500/10 text-red-300",
  "Logic Bug": "border-amber-500/30 bg-amber-500/10 text-amber-300",
  "Edge Case": "border-sky-500/30 bg-sky-500/10 text-sky-300",
  Clean: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
};

const PROVIDER_LABELS: Record<string, string> = {
  gemini: "Gemini",
  anthropic: "Claude",
  groq: "Groq",
  openai: "OpenAI",
  mistral: "Mistral",
  openrouter: "OpenRouter",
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
    description: "High-confidence security flaws, logic bugs, and critical edge cases.",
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
    description: "Error handling, race conditions, null/empty edge cases, and maintainability.",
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
      getRecentActivity(10),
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
      label: "Issues Caught",
      value: overview?.total_vulnerabilities ?? 0,
      sub: `${overview?.critical_vulnerabilities ?? 0} critical findings`,
      icon: ShieldAlert,
    },
    {
      label: "Reviewer Precision",
      value:
        overview?.precision_rate !== null && overview?.precision_rate !== undefined
          ? `${overview.precision_rate}%`
          : "—",
      sub: `${overview?.dismissed_findings ?? 0} dismissed false positive(s)`,
      icon: CheckCircle2,
    },
    {
      label: "Avg Latency & Tokens",
      value: formatLatency(overview?.avg_scan_latency_ms),
      sub: `${(overview?.total_tokens_used ?? 0).toLocaleString()} used · ${(overview?.total_tokens_saved ?? 0).toLocaleString()} saved`,
      icon: Zap,
    },
  ];

  const activeProfile =
    REVIEW_MODES.find((mode) => mode.value === reviewMode) ?? REVIEW_MODES[0];
  const nonZeroSeverity = (analytics?.severity_distribution ?? []).filter((d) => d.count > 0);
  const providerPerf = analytics?.provider_performance ?? [];
  const aiConfigured = overview?.ai_configured ?? overview?.gemini_configured ?? false;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Security Overview</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            Multi-provider observability, precision feedback, and automated PR review telemetry.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {overview?.active_provider && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300">
              <Cpu className="h-3.5 w-3.5" />
              Active: {PROVIDER_LABELS[overview.active_provider] ?? overview.active_provider}
            </span>
          )}
          {overview && !aiConfigured && (
            <Link
              href="/settings"
              className="rounded-full bg-white px-4 py-2 text-xs font-semibold text-[#0A0B0E] transition hover:bg-zinc-200"
            >
              Connect AI Provider Key
            </Link>
          )}
          {overview && !overview.github_connected && (
            <Link
              href="/repositories"
              className="rounded-full border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-medium text-white transition hover:bg-white/[0.12]"
            >
              Connect GitHub App
            </Link>
          )}
        </div>
      </div>

      {loadError && (
        <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-medium text-red-300">
          {loadError}
        </div>
      )}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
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

      {/* PR Review History Feed */}
      <section className="rounded-2xl border border-border bg-card p-5 shadow-card">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">PR Review History Feed</h2>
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
                  <th className="py-2.5 pr-4">Provider</th>
                  <th className="py-2.5 pr-4">Latency</th>
                  <th className="py-2.5 pr-4">Tokens</th>
                  <th className="py-2.5 pr-4">Categories</th>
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
                    <td className="py-3 pr-4">
                      <div className="font-mono text-slate-200">
                        {item.pr_number ? `PR #${item.pr_number}` : "—"}
                      </div>
                      {item.pr_title && (
                        <p className="max-w-[220px] truncate text-[11px] text-muted-foreground">
                          {item.pr_title}
                        </p>
                      )}
                    </td>
                    <td className="py-3 pr-4">
                      <span className="inline-flex rounded-full border border-white/15 bg-white/[0.05] px-2.5 py-0.5 text-[11px] font-medium text-slate-200">
                        {PROVIDER_LABELS[item.provider] ?? item.provider}
                      </span>
                    </td>
                    <td className="py-3 pr-4 font-mono text-muted-foreground">
                      {formatLatency(item.processing_duration_ms)}
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-300">
                      {item.tokens_used > 0
                        ? item.tokens_used.toLocaleString()
                        : item.tokens_saved.toLocaleString()}
                    </td>
                    <td className="py-3 pr-4">
                      <div className="flex flex-wrap gap-1">
                        {(item.finding_categories.length > 0
                          ? item.finding_categories
                          : ["Clean"]
                        ).map((badge) => (
                          <span
                            key={badge}
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                              CATEGORY_BADGE_STYLES[badge] ??
                              "border-white/15 bg-white/[0.05] text-slate-300"
                            }`}
                          >
                            {badge}
                          </span>
                        ))}
                      </div>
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

      {/* Provider Performance Comparison */}
      <section className="rounded-2xl border border-border bg-card p-5 shadow-card">
        <h2 className="text-sm font-semibold text-white">Provider Performance Comparison</h2>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Compare average review latency, volume, and false-positive dismissal rate across AI
          providers.
        </p>
        {providerPerf.length === 0 ? (
          <p className="py-6 text-center text-xs text-muted-foreground">
            Run reviews with one or more providers to see performance comparisons.
          </p>
        ) : (
          <div className="mt-4 grid gap-6 lg:grid-cols-2">
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={providerPerf}>
                  <XAxis dataKey="provider" stroke="#64748B" fontSize={11} />
                  <YAxis stroke="#64748B" fontSize={11} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Bar
                    dataKey="avg_latency_ms"
                    name="Avg Latency (ms)"
                    fill="#60A5FA"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-3">Provider</th>
                    <th className="py-2 pr-3">Reviews</th>
                    <th className="py-2 pr-3">Avg Latency</th>
                    <th className="py-2 pr-3">Tokens</th>
                    <th className="py-2">Dismissed</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/70">
                  {providerPerf.map((row) => (
                    <tr key={row.provider}>
                      <td className="py-2.5 pr-3 font-medium text-white">
                        {PROVIDER_LABELS[row.provider] ?? row.provider}
                      </td>
                      <td className="py-2.5 pr-3 text-slate-200">{row.total_reviews}</td>
                      <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                        {formatLatency(row.avg_latency_ms)}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-slate-300">
                        {row.total_tokens_used.toLocaleString()}
                      </td>
                      <td className="py-2.5 text-muted-foreground">
                        {row.dismissed_findings} / {row.total_findings}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
