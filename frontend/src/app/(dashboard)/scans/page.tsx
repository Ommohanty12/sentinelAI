"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { SeverityBadge } from "@/components/shared/severity-badge";
import { StatusBadge } from "@/components/shared/status-badge";
import { listScans } from "@/lib/api/scans";
import type { ScanResult, ScanStatus, SeverityLevel } from "@/types/api";

function ScansListInner() {
  const searchParams = useSearchParams();
  const initialRepoId = searchParams.get("repository_id") ?? undefined;
  const [scanStatus, setScanStatus] = useState<string>("");
  const [severity, setSeverity] = useState<string>("");
  const [items, setItems] = useState<ScanResult[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    listScans({
      scanType: "github_pr",
      scanStatus: (scanStatus || undefined) as ScanStatus | undefined,
      severity: (severity || undefined) as SeverityLevel | undefined,
      repositoryId: initialRepoId,
    })
      .then((res) => {
        if (active) setItems(res.items);
      })
      .catch(() => {
        // Surface empty state gracefully
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [initialRepoId, scanStatus, severity]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">PR Scan History</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            Inspect automated security reviews across your connected GitHub Pull Requests.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <select
            aria-label="Filter by status"
            value={scanStatus}
            onChange={(e) => setScanStatus(e.target.value)}
            className="rounded-xl border border-border bg-card px-3.5 py-2 text-xs font-medium text-slate-200 outline-none focus:border-white/25"
          >
            <option value="">All Statuses</option>
            <option value="queued">Queued</option>
            <option value="processing">Processing</option>
            <option value="completed">Completed</option>
            <option value="partial">Partial</option>
            <option value="failed">Failed</option>
          </select>

          <select
            aria-label="Filter by severity"
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="rounded-xl border border-border bg-card px-3.5 py-2 text-xs font-medium text-slate-200 outline-none focus:border-white/25"
          >
            <option value="">All Severities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
            <option value="Info">Info</option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-border bg-card p-5 shadow-card">
        {loading ? (
          <p className="py-8 text-center text-xs text-muted-foreground">Loading scans...</p>
        ) : items.length === 0 ? (
          <p className="py-8 text-center text-xs text-muted-foreground">
            No scans match your current filters.
          </p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              <tr>
                <th className="py-2.5 pr-4">Repository</th>
                <th className="py-2.5 pr-4">Pull Request</th>
                <th className="py-2.5 pr-4">Provider</th>
                <th className="py-2.5 pr-4">Date</th>
                <th className="py-2.5 pr-4">Status</th>
                <th className="py-2.5 pr-4">Findings</th>
                <th className="py-2.5 pr-4">Severity</th>
                <th className="py-2.5 pr-4">Duration</th>
                <th className="py-2.5">Report</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/70">
              {items.map((scan) => (
                <tr key={scan.id} className="transition hover:bg-white/[0.02]">
                  <td className="py-3 pr-4 font-medium text-white">
                    {scan.repository_name ?? "—"}
                  </td>
                  <td className="py-3 pr-4 font-mono text-muted-foreground">
                    <div>{scan.pr_number ? `PR #${scan.pr_number}` : "—"}</div>
                    {scan.pr_title && (
                      <p className="max-w-[200px] truncate font-sans text-[11px] text-slate-400">
                        {scan.pr_title}
                      </p>
                    )}
                  </td>
                  <td className="py-3 pr-4">
                    <span className="rounded-full border border-white/15 bg-white/[0.05] px-2.5 py-0.5 text-[11px] text-slate-200">
                      {scan.provider || "gemini"}
                    </span>
                  </td>
                  <td className="py-3 pr-4 text-muted-foreground">
                    {new Date(scan.created_at).toLocaleString()}
                  </td>
                  <td className="py-3 pr-4">
                    <StatusBadge status={scan.scan_status} />
                  </td>
                  <td className="py-3 pr-4 font-medium text-slate-200">{scan.total_findings}</td>
                  <td className="py-3 pr-4">
                    <SeverityBadge severity={scan.highest_severity} />
                  </td>
                  <td className="py-3 pr-4 text-muted-foreground">
                    {scan.processing_duration_ms !== null
                      ? `${scan.processing_duration_ms} ms`
                      : "—"}
                  </td>
                  <td className="py-3">
                    <Link
                      href={`/scans/${scan.id}`}
                      className="font-medium text-white hover:underline"
                    >
                      View Details
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export default function ScansPage() {
  return (
    <Suspense
      fallback={
        <div className="p-8 text-center text-xs text-muted-foreground">Loading scan history...</div>
      }
    >
      <ScansListInner />
    </Suspense>
  );
}
