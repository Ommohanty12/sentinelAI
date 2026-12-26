import { apiRequest } from "@/lib/api/client";
import type { AIStatusResponse, VerifyKeyResponse } from "@/types/api";

export async function getAIStatus(): Promise<AIStatusResponse> {
  const res = await apiRequest<AIStatusResponse>("/api/v1/ai/status");
  if (!res.data) {
    throw new Error("Empty AI status response");
  }
  return res.data;
}

export async function verifyGeminiKey(apiKey: string): Promise<VerifyKeyResponse> {
  const res = await apiRequest<VerifyKeyResponse>("/api/v1/ai/verify-key", {
    method: "POST",
    body: JSON.stringify({ api_key: apiKey }),
  });
  if (!res.data) {
    throw new Error("Empty verification response");
  }
  return res.data;
}

export async function configureGeminiKey(apiKey: string): Promise<AIStatusResponse> {
  const res = await apiRequest<AIStatusResponse>("/api/v1/ai/configure", {
    method: "POST",
    body: JSON.stringify({ api_key: apiKey }),
  });
  if (!res.data) {
    throw new Error("Empty configure response");
  }
  return res.data;
}

export async function deleteGeminiKey(): Promise<void> {
  await apiRequest<{ configured: boolean }>("/api/v1/ai/configure", {
    method: "DELETE",
  });
}
