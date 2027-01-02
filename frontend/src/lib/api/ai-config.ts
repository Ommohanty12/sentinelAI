import { apiRequest } from "@/lib/api/client";
import type { AIProviderName, AIStatusResponse, VerifyKeyResponse } from "@/types/api";

export async function getAIStatus(provider?: AIProviderName): Promise<AIStatusResponse> {
  const qs = provider ? `?provider=${encodeURIComponent(provider)}` : "";
  const res = await apiRequest<AIStatusResponse>(`/api/settings/provider${qs}`);
  if (!res.data) {
    throw new Error("Empty AI status response");
  }
  return res.data;
}

export async function verifyAndSaveProviderKey(
  apiKey: string,
  provider?: AIProviderName,
): Promise<AIStatusResponse> {
  const res = await apiRequest<AIStatusResponse>("/api/settings/provider", {
    method: "POST",
    body: JSON.stringify({ api_key: apiKey, provider, verify_only: false }),
  });
  if (!res.data) {
    throw new Error("Empty provider configuration response");
  }
  return res.data;
}

export async function verifyProviderKey(
  apiKey: string,
  provider?: AIProviderName,
): Promise<VerifyKeyResponse> {
  const res = await apiRequest<VerifyKeyResponse>("/api/settings/provider", {
    method: "POST",
    body: JSON.stringify({ api_key: apiKey, provider, verify_only: true }),
  });
  if (!res.data) {
    throw new Error("Empty verification response");
  }
  return res.data;
}

export async function deleteProviderKey(provider?: AIProviderName): Promise<void> {
  const qs = provider ? `?provider=${encodeURIComponent(provider)}` : "";
  await apiRequest<{ configured: boolean }>(`/api/settings/provider${qs}`, {
    method: "DELETE",
  });
}

// Backward-compatible exports
export const verifyGeminiKey = verifyProviderKey;
export const configureGeminiKey = verifyAndSaveProviderKey;
export const deleteGeminiKey = deleteProviderKey;
