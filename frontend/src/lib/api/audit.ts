import { apiRequest } from "@/lib/api/client";
import type { AuditLogItem, PaginationMeta } from "@/types/api";

export async function listAuditLogs(params?: {
  eventType?: string;
  page?: number;
  pageSize?: number;
}): Promise<{ items: AuditLogItem[]; pagination: PaginationMeta }> {
  const qs = new URLSearchParams();
  if (params?.eventType) qs.set("event_type", params.eventType);
  if (params?.page) qs.set("page", String(params.page));
  if (params?.pageSize) qs.set("page_size", String(params.pageSize));
  const query = qs.toString();
  const res = await apiRequest<{ items: AuditLogItem[]; pagination: PaginationMeta }>(
    `/api/v1/audit-logs${query ? `?${query}` : ""}`,
  );
  if (!res.data) throw new Error("Empty audit logs response");
  return res.data;
}
