"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ExternalLink, FolderGit2, GitBranch, Loader2, Power, Trash2 } from "lucide-react";
import { ApiClientError } from "@/lib/api/client";
import {
  disconnectRepository,
  getGitHubInstallUrl,
  listRepositories,
  toggleRepositoryMonitoring,
} from "@/lib/api/github";
import type { Repository } from "@/types/api";

export default function RepositoriesPage() {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    setLoading(true);
    try {
      setRepos(await listRepositories());
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to load repositories.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function handleConnectGitHub() {
    setError(null);
    setConnecting(true);
    try {
      const url = await getGitHubInstallUrl();
      window.location.href = url;
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to initiate GitHub setup.");
      setConnecting(false);
    }
  }

  async function handleToggle(repo: Repository) {
    try {
      const updated = await toggleRepositoryMonitoring(repo.id, !repo.monitoring_enabled);
      setRepos((prev) =>
        prev.map((r) =>
          r.id === repo.id ? { ...r, monitoring_enabled: updated.monitoring_enabled } : r,
        ),
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to update repository.");
    }
  }

  async function handleDisconnect(repoId: string) {
    try {
      await disconnectRepository(repoId);
      setRepos((prev) => prev.filter((r) => r.id !== repoId));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to disconnect repository.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            Connected Repositories
          </h1>
          <p className="mt-1 text-xs text-muted-foreground">
            Install the SentinelAI GitHub App to automatically review every Pull Request you push
            from your editor.
          </p>
        </div>
        <button
          type="button"
          disabled={connecting}
          onClick={handleConnectGitHub}
          className="inline-flex items-center gap-2 rounded-full bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground transition hover:bg-primary-hover disabled:opacity-50"
        >
          {connecting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FolderGit2 className="h-3.5 w-3.5" />}
          <span>{connecting ? "Redirecting..." : "Connect GitHub"}</span>
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-medium text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-border bg-card p-8 text-center text-xs text-muted-foreground shadow-card">
          Loading repositories...
        </div>
      ) : repos.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border bg-card p-10 text-center shadow-card">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-white">
            <FolderGit2 className="h-5 w-5" />
          </span>
          <p className="mt-4 text-sm font-semibold text-white">No repositories connected yet</p>
          <p className="mx-auto mt-1 max-w-md text-xs text-muted-foreground">
            Click Connect GitHub, choose the repositories you want watched, and SentinelAI will
            review every pull request automatically.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {repos.map((repo) => (
            <div
              key={repo.id}
              className="bento-sheen space-y-4 rounded-2xl border border-border bg-card p-5 shadow-card"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-white">{repo.full_name}</h2>
                  <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                    <span className="capitalize">{repo.visibility}</span>
                    {repo.default_branch && (
                      <span className="inline-flex items-center gap-1">
                        <GitBranch className="h-3.5 w-3.5" />
                        {repo.default_branch}
                      </span>
                    )}
                    <span>{repo.total_prs_scanned} PRs scanned</span>
                  </div>
                </div>
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                    repo.monitoring_enabled
                      ? "border-emerald-500/25 bg-emerald-500/10 text-emerald-400"
                      : "border-white/10 bg-white/[0.04] text-muted-foreground"
                  }`}
                >
                  {repo.monitoring_enabled ? "Monitoring Active" : "Paused"}
                </span>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggle(repo)}
                    className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-white/20 hover:text-white"
                  >
                    <Power className="h-3.5 w-3.5" />
                    <span>{repo.monitoring_enabled ? "Disable" : "Enable"}</span>
                  </button>
                  <Link
                    href={`/scans?repository_id=${repo.id}`}
                    className="rounded-full border border-border bg-surface px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-white/20 hover:text-white"
                  >
                    Scan History
                  </Link>
                  <a
                    href={`https://github.com/${repo.full_name}`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition hover:text-white"
                  >
                    <span>GitHub</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
                <button
                  type="button"
                  onClick={() => handleDisconnect(repo.id)}
                  className="inline-flex items-center gap-1 rounded-full border border-red-500/25 bg-red-500/10 px-3 py-1.5 text-xs font-medium text-red-300 transition hover:bg-red-500/20"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Disconnect</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
