"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { ApiClientError } from "@/lib/api/client";
import { connectGitHubInstallation } from "@/lib/api/github";

function GitHubCallbackInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const installationId = searchParams.get("installation_id");
    const setupAction = searchParams.get("setup_action") ?? "install";
    const code = searchParams.get("code");
    const state = searchParams.get("state");

    if (!installationId || !code || !state) {
      setError("Missing GitHub installation authorization parameters.");
      return;
    }

    connectGitHubInstallation({
      installation_id: Number(installationId),
      setup_action: setupAction,
      code,
      state,
    })
      .then(() => {
        router.replace("/repositories");
      })
      .catch((err) => {
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Failed to verify and connect GitHub App installation.",
        );
      });
  }, [router, searchParams]);

  return (
    <div className="mx-auto max-w-lg rounded-2xl border border-border bg-card p-8 text-center shadow-card">
      {error ? (
        <div className="space-y-4">
          <p className="text-sm font-medium text-red-400">{error}</p>
          <Link
            href="/repositories"
            className="inline-block rounded-full bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground"
          >
            Back to Repositories
          </Link>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-6 w-6 animate-spin text-white" />
          <p className="text-sm text-slate-200">Verifying GitHub installation ownership...</p>
        </div>
      )}
    </div>
  );
}

export default function GitHubCallbackPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-lg rounded-2xl border border-border bg-card p-8 text-center text-xs text-muted-foreground">
          Finalizing GitHub setup...
        </div>
      }
    >
      <GitHubCallbackInner />
    </Suspense>
  );
}
