import { apiRequest } from "@/lib/api/client";
import type { AdminHealth, AdminMetrics, AdminWebhookEvent, PaginationMeta } from "@/types/api";

export async function getAdminMetrics(): Promise<AdminMetrics> {
  const res = await apiRequest<AdminMetrics>("/api/v1/admin/metrics");
  if (!res.data) throw new Error("Empty admin metrics response");
  return res.data;
}

export async function getAdminWebhookEvents(params?: {
  status?: string;
  page?: number;
  pageSize?: number;
}): Promise<{ items: AdminWebhookEvent[]; pagination: PaginationMeta }> {
  const qs = new URLSearchParams();
  if (params?.status) qs.set("status", params.status);
  if (params?.page) qs.set("page", String(params.page));
  if (params?.pageSize) qs.set("page_size", String(params.pageSize));
  const query = qs.toString();
  const res = await apiRequest<{ items: AdminWebhookEvent[]; pagination: PaginationMeta }>(
    `/api/v1/admin/webhook-events${query ? `?${query}` : ""}`,
  );
  if (!res.data) throw new Error("Empty admin webhook events response");
  return res.data;
}

export async function getAdminHealth(): Promise<AdminHealth> {
  const res = await apiRequest<AdminHealth>("/api/v1/admin/health");
  if (!res.data) throw new Error("Empty admin health response");
  return res.data;
}
