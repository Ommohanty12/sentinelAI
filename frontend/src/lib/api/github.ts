import { apiRequest } from "@/lib/api/client";
import type { GitHubInstallation, Repository } from "@/types/api";

export async function getGitHubInstallUrl(): Promise<string> {
  const res = await apiRequest<{ install_url: string }>("/api/v1/github/install-url");
  if (!res.data?.install_url) throw new Error("Missing install URL");
  return res.data.install_url;
}

export async function connectGitHubInstallation(payload: {
  installation_id: number;
  setup_action: string;
  code: string;
  state: string;
}): Promise<{ installation: GitHubInstallation; repositories: Repository[] }> {
  const res = await apiRequest<{ installation: GitHubInstallation; repositories: Repository[] }>(
    "/api/v1/github/connect",
    { method: "POST", body: JSON.stringify(payload) },
  );
  if (!res.data) throw new Error("Empty GitHub connect response");
  return res.data;
}

export async function listRepositories(): Promise<Repository[]> {
  const res = await apiRequest<Repository[]>("/api/v1/github/repositories");
  return res.data ?? [];
}

export async function listInstallations(): Promise<GitHubInstallation[]> {
  const res = await apiRequest<GitHubInstallation[]>("/api/v1/github/installations");
  return res.data ?? [];
}

export async function toggleRepositoryMonitoring(
  repositoryId: string,
  monitoringEnabled: boolean,
): Promise<Repository> {
  const res = await apiRequest<Repository>(`/api/v1/github/repositories/${repositoryId}`, {
    method: "PATCH",
    body: JSON.stringify({ monitoring_enabled: monitoringEnabled }),
  });
  if (!res.data) throw new Error("Empty repository response");
  return res.data;
}

export async function disconnectRepository(repositoryId: string): Promise<void> {
  await apiRequest<{ disconnected: boolean }>(`/api/v1/github/repositories/${repositoryId}`, {
    method: "DELETE",
  });
}
