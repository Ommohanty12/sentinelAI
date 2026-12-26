import { createClient } from "@/lib/supabase/client";
import type { ApiError, ApiResponse } from "@/types/api";

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly errorCode: string;

  constructor(message: string, status: number, errorCode: string) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<ApiResponse<T>> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!baseUrl) {
    throw new ApiClientError("API base URL is not configured", 500, "CONFIG_ERROR");
  }

  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (session?.access_token) {
    headers.set("Authorization", `Bearer ${session.access_token}`);
  }

  const response = await fetch(`${baseUrl.replace(/\/$/, "")}${path}`, {
    ...options,
    headers,
  });

  const payload = (await response.json()) as ApiResponse<T> | ApiError;
  if (!response.ok || !payload.success) {
    const errPayload = payload as ApiError;
    throw new ApiClientError(
      errPayload.message || "Request failed",
      response.status,
      errPayload.error_code || "API_ERROR",
    );
  }

  return payload as ApiResponse<T>;
}
