"use client";

import { useEffect, useState } from "react";
import { listAuditLogs } from "@/lib/api/audit";
import type { AuditLogItem } from "@/types/api";

export default function AuditLogsPage() {
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listAuditLogs({ pageSize: 50 })
      .then((res) => setItems(res.items))
      .catch(() => {
        // Show empty state cleanly
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Audit Logs</h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Chronological security and operational events for your workspace (secrets and source
          code are never logged).
        </p>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-border bg-card p-5 shadow-card">
        {loading ? (
          <p className="py-8 text-center text-xs text-muted-foreground">Loading audit logs...</p>
        ) : items.length === 0 ? (
          <p className="py-8 text-center text-xs text-muted-foreground">No audit events yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              <tr>
                <th className="py-2.5 pr-4">Timestamp</th>
                <th className="py-2.5 pr-4">Event</th>
                <th className="py-2.5">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/70">
              {items.map((item) => (
                <tr key={item.id} className="transition hover:bg-white/[0.02]">
                  <td className="py-3 pr-4 text-muted-foreground">
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td className="py-3 pr-4 font-mono text-[11px] font-medium text-accent">
                    {item.event_type}
                  </td>
                  <td className="py-3 text-slate-200">{item.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
