"use client";

import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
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
import { getDashboardAnalytics } from "@/lib/api/dashboard";
import type { AnalyticsResponse } from "@/types/api";

const COLORS = ["#EF4444", "#FB923C", "#F59E0B", "#60A5FA", "#64748B"];

const TOOLTIP_STYLE = {
  backgroundColor: "#14171D",
  borderColor: "#222630",
  color: "#F4F5F7",
  borderRadius: "12px",
  fontSize: "12px",
};

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsResponse | null>(null);

  useEffect(() => {
    let active = true;
    getDashboardAnalytics({ scanType: "github_pr" })
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {
        // Handled cleanly with empty states
      });
    return () => {
      active = false;
    };
  }, []);

  const severityData = (data?.severity_distribution ?? []).filter((d) => d.count > 0);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Security Analytics</h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Historical pull request vulnerability trends across your connected GitHub repositories.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
          <h2 className="text-sm font-semibold text-white">1. Severity Distribution</h2>
          <div className="mt-4 h-64">
            {severityData.length === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
                No findings recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={severityData}
                    dataKey="count"
                    nameKey="severity"
                    innerRadius={52}
                    outerRadius={84}
                    stroke="#14171D"
                    strokeWidth={2}
                  >
                    {severityData.map((entry, idx) => (
                      <Cell key={entry.severity} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
          <h2 className="text-sm font-semibold text-white">2. Weekly Scanning Activity</h2>
          <div className="mt-4 h-64">
            {(data?.weekly_activity.length ?? 0) === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
                No weekly activity recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.weekly_activity ?? []}>
                  <XAxis dataKey="week_start" stroke="#64748B" fontSize={11} />
                  <YAxis stroke="#64748B" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Bar dataKey="pr_scans" name="GitHub PRs" fill="#60A5FA" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
          <h2 className="text-sm font-semibold text-white">3. Vulnerabilities Over Time</h2>
          <div className="mt-4 h-64">
            {(data?.vulnerabilities_over_time.length ?? 0) === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
                No timeline trend data yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.vulnerabilities_over_time ?? []}>
                  <XAxis dataKey="date" stroke="#64748B" fontSize={11} />
                  <YAxis stroke="#64748B" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Area type="monotone" dataKey="critical" stroke="#EF4444" fill="#EF4444" fillOpacity={0.2} />
                  <Area type="monotone" dataKey="high" stroke="#FB923C" fill="#FB923C" fillOpacity={0.16} />
                  <Area type="monotone" dataKey="medium" stroke="#F59E0B" fill="#F59E0B" fillOpacity={0.16} />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
          <h2 className="text-sm font-semibold text-white">4. Repository Security Comparison</h2>
          <div className="mt-4 h-64">
            {(data?.repository_comparison.length ?? 0) === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
                No repository PR scans recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.repository_comparison ?? []}>
                  <XAxis dataKey="repository_name" stroke="#64748B" fontSize={11} />
                  <YAxis stroke="#64748B" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Bar dataKey="total_findings" name="Findings" fill="#60A5FA" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="critical_count" name="Critical" fill="#EF4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
        <h2 className="text-sm font-semibold text-white">5. Security Category Distribution</h2>
        <div className="mt-4 h-64">
          {(data?.category_distribution.length ?? 0) === 0 ? (
            <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
              No categorized findings yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.category_distribution ?? []} layout="vertical">
                <XAxis type="number" stroke="#64748B" fontSize={11} allowDecimals={false} />
                <YAxis type="category" dataKey="category" stroke="#8A909C" fontSize={11} width={160} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="count" name="Findings" fill="#FFFFFF" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="rounded-2xl border border-border bg-card p-5 shadow-card">
        <h2 className="text-sm font-semibold text-white">6. Provider Performance Comparison</h2>
        <div className="mt-4 h-64">
          {(data?.provider_performance.length ?? 0) === 0 ? (
            <div className="flex h-full items-center justify-center text-xs text-muted-foreground">
              No provider latency telemetry recorded yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.provider_performance ?? []}>
                <XAxis dataKey="provider" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar
                  dataKey="avg_latency_ms"
                  name="Avg Latency (ms)"
                  fill="#60A5FA"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="total_reviews"
                  name="Total Reviews"
                  fill="#34D399"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
}
