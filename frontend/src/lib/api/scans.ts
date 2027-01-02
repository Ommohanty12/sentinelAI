import { apiRequest } from "@/lib/api/client";
import type { PaginationMeta, ScanResult, ScanStatus, ScanType, SeverityLevel } from "@/types/api";

export async function listScans(params?: {
  scanType?: ScanType;
  scanStatus?: ScanStatus;
  severity?: SeverityLevel;
  repositoryId?: string;
  from?: string;
  to?: string;
  page?: number;
  pageSize?: number;
}): Promise<{ items: ScanResult[]; pagination: PaginationMeta }> {
  const qs = new URLSearchParams();
  if (params?.scanType) qs.set("scan_type", params.scanType);
  if (params?.scanStatus) qs.set("scan_status", params.scanStatus);
  if (params?.severity) qs.set("severity", params.severity);
  if (params?.repositoryId) qs.set("repository_id", params.repositoryId);
  if (params?.from) qs.set("from", params.from);
  if (params?.to) qs.set("to", params.to);
  if (params?.page) qs.set("page", String(params.page));
  if (params?.pageSize) qs.set("page_size", String(params.pageSize));
  const query = qs.toString();
  const res = await apiRequest<{ items: ScanResult[]; pagination: PaginationMeta }>(
    `/api/v1/scans${query ? `?${query}` : ""}`,
  );
  if (!res.data) throw new Error("Empty scans response");
  return res.data;
}

export async function getScanDetail(scanId: string): Promise<ScanResult> {
  const res = await apiRequest<ScanResult>(`/api/v1/scans/${scanId}`);
  if (!res.data) throw new Error("Empty scan detail response");
  return res.data;
}

export async function dismissFinding(
  scanId: string,
  findingId: string,
  dismissed = true,
): Promise<{ dismissed: boolean }> {
  const res = await apiRequest<{ dismissed: boolean }>(
    `/api/v1/scans/${scanId}/findings/${findingId}/dismiss`,
    {
      method: "POST",
      body: JSON.stringify({ dismissed }),
    },
  );
  if (!res.data) throw new Error("Empty finding dismiss response");
  return res.data;
}
