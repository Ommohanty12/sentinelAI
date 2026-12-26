import { apiRequest } from "@/lib/api/client";
import type { AnalyticsResponse, OverviewKPIs, RecentActivityItem } from "@/types/api";

export async function getDashboardOverview(
  scanType: "github_pr" | "sandbox" | "all" = "github_pr",
): Promise<OverviewKPIs> {
  const res = await apiRequest<OverviewKPIs>(`/api/v1/dashboard/overview?scan_type=${scanType}`);
  if (!res.data) throw new Error("Empty overview response");
  return res.data;
}

export async function getDashboardAnalytics(params?: {
  scanType?: "github_pr" | "sandbox" | "all";
  repositoryId?: string;
  from?: string;
  to?: string;
}): Promise<AnalyticsResponse> {
  const qs = new URLSearchParams();
  if (params?.scanType) qs.set("scan_type", params.scanType);
  if (params?.repositoryId) qs.set("repository_id", params.repositoryId);
  if (params?.from) qs.set("from", params.from);
  if (params?.to) qs.set("to", params.to);
  const query = qs.toString();
  const res = await apiRequest<AnalyticsResponse>(
    `/api/v1/dashboard/analytics${query ? `?${query}` : ""}`,
  );
  if (!res.data) throw new Error("Empty analytics response");
  return res.data;
}

export async function getRecentActivity(limit = 10): Promise<RecentActivityItem[]> {
  const res = await apiRequest<RecentActivityItem[]>(`/api/v1/dashboard/activity?limit=${limit}`);
  return res.data ?? [];
}
