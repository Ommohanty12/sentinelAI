"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, EyeOff, RotateCcw, ShieldAlert } from "lucide-react";
import { SeverityBadge } from "@/components/shared/severity-badge";
import { StatusBadge } from "@/components/shared/status-badge";
import { dismissFinding } from "@/lib/api/scans";
import type { ScanResult, SecurityFinding } from "@/types/api";

export function FindingsPanel({ result }: { result: ScanResult | null }) {
  const [findings, setFindings] = useState<SecurityFinding[]>(result?.findings ?? []);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  useEffect(() => {
    setFindings(result?.findings ?? []);
  }, [result]);

  if (!result) {
    return (
      <div className="flex h-full min-h-[340px] flex-col items-center justify-center rounded-2xl border border-dashed border-border bg-card p-8 text-center shadow-card">
        <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-foreground">
          <ShieldAlert className="h-5 w-5" />
        </span>
        <p className="mt-4 text-sm font-semibold text-foreground">Loading scan findings...</p>
        <p className="mt-1 max-w-sm text-xs text-muted-foreground">
          Connect a GitHub repository and open a pull request to inspect grounded security findings.
        </p>
      </div>
    );
  }

  async function handleToggleDismiss(finding: SecurityFinding) {
    if (!result) return;
    const nextState = !finding.dismissed;
    setUpdatingId(finding.id);
    try {
      await dismissFinding(result.id, finding.id, nextState);
      setFindings((prev) =>
        prev.map((item) =>
          item.id === finding.id ? { ...item, dismissed: nextState } : item,
        ),
      );
    } catch {
      // Ignore transient errors cleanly
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <div className="space-y-5 rounded-2xl border border-border bg-card p-6 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-base font-semibold text-foreground">PR Scan Results</h2>
            <StatusBadge status={result.scan_status} />
            <span className="rounded-full border border-white/15 bg-white/[0.05] px-2.5 py-0.5 text-[11px] font-medium text-slate-200">
              {result.provider || "gemini"}
            </span>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            {result.repository_name ? `${result.repository_name} · ` : ""}
            {result.pr_number ? `PR #${result.pr_number} · ` : ""}
            {result.pr_title ? `${result.pr_title} · ` : ""}
            {result.total_findings} finding{result.total_findings === 1 ? "" : "s"}
            {result.processing_duration_ms !== null
              ? ` · ${result.processing_duration_ms} ms`
              : ""}
            {result.tokens_used > 0 ? ` · ${result.tokens_used.toLocaleString()} tokens` : ""}
          </p>
        </div>
        <SeverityBadge severity={result.highest_severity} />
      </div>

      {result.summary && (
        <p className="rounded-xl border border-border bg-surface p-4 text-sm leading-relaxed text-slate-200">
          {result.summary}
        </p>
      )}

      {findings.length === 0 ? (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-4 text-sm font-medium text-emerald-300">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-400" />
          <span>No security vulnerabilities or logic issues detected in this pull request.</span>
        </div>
      ) : (
        <div className="space-y-3.5">
          {findings.map((finding) => (
            <div
              key={finding.id}
              className={`space-y-3 rounded-xl border border-border bg-surface p-4 ${
                finding.dismissed ? "opacity-60" : ""
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <SeverityBadge severity={finding.severity} />
                  <span className="text-sm font-semibold text-foreground">{finding.title}</span>
                  {finding.dismissed && (
                    <span className="rounded-full border border-slate-500/30 bg-slate-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-300">
                      Dismissed
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs text-muted-foreground">
                    {finding.category} · Confidence {(finding.confidence * 100).toFixed(0)}%
                  </span>
                  <button
                    type="button"
                    disabled={updatingId === finding.id}
                    onClick={() => void handleToggleDismiss(finding)}
                    className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-white/[0.04] px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:bg-white/[0.1] disabled:opacity-50"
                  >
                    {finding.dismissed ? (
                      <>
                        <RotateCcw className="h-3 w-3" />
                        <span>Restore</span>
                      </>
                    ) : (
                      <>
                        <EyeOff className="h-3 w-3" />
                        <span>Dismiss False Positive</span>
                      </>
                    )}
                  </button>
                </div>
              </div>

              <p className="font-mono text-xs text-slate-400">
                {finding.file_path}
                {finding.line_start !== null ? `:${finding.line_start}` : ""}
                {finding.line_end !== null && finding.line_end !== finding.line_start
                  ? `-${finding.line_end}`
                  : ""}
              </p>

              <p className="text-sm leading-relaxed text-slate-300">{finding.description}</p>

              <pre className="overflow-x-auto rounded-xl border border-border bg-editor p-3.5 font-mono text-xs text-slate-200">
                {finding.evidence}
              </pre>

              {finding.suggested_fix_code && (
                <div className="space-y-1.5">
                  <p className="text-xs font-semibold text-emerald-300">One-Click Suggested Fix</p>
                  <pre className="overflow-x-auto rounded-xl border border-emerald-500/20 bg-emerald-500/[0.04] p-3.5 font-mono text-xs text-emerald-200">
                    {finding.suggested_fix_code}
                  </pre>
                </div>
              )}

              <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3.5 text-xs leading-relaxed text-slate-200">
                <span className="font-semibold text-white">Recommended Fix: </span>
                {finding.recommendation}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
