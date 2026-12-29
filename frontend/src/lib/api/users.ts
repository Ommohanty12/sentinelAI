import { apiRequest } from "@/lib/api/client";
import type { ReviewMode, UserProfile } from "@/types/api";

export async function getMyProfile(): Promise<UserProfile> {
  const res = await apiRequest<UserProfile>("/api/v1/users/me");
  if (!res.data) throw new Error("Empty profile response");
  return res.data;
}

export async function updateMyProfile(payload: {
  full_name?: string;
  avatar_url?: string;
  onboarding_completed?: boolean;
  review_mode?: ReviewMode;
}): Promise<UserProfile> {
  const res = await apiRequest<UserProfile>("/api/v1/users/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
  if (!res.data) throw new Error("Empty profile update response");
  return res.data;
}

export async function exportMyData(): Promise<Record<string, unknown>> {
  const res = await apiRequest<Record<string, unknown>>("/api/v1/users/me/export");
  return res.data ?? {};
}

export async function deleteMyAccount(): Promise<void> {
  await apiRequest<{ deleted: boolean }>("/api/v1/users/me", {
    method: "DELETE",
    body: JSON.stringify({ confirmation: "DELETE" }),
  });
}
