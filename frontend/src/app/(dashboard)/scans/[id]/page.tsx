"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft, ExternalLink } from "lucide-react";
import { FindingsPanel } from "@/components/shared/findings-panel";
import { getScanDetail } from "@/lib/api/scans";
import type { ScanResult } from "@/types/api";

export default function ScanDetailPage() {
  const params = useParams<{ id: string }>();
  const [scan, setScan] = useState<ScanResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params.id) return;
    getScanDetail(params.id)
      .then(setScan)
      .catch(() => setError("Unable to load scan details."));
  }, [params.id]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          href="/scans"
          className="inline-flex items-center gap-2 text-xs font-medium text-muted-foreground transition hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Scan History</span>
        </Link>
        {scan?.review_url && (
          <a
            href={scan.review_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.05] px-4 py-1.5 text-xs font-medium text-white transition hover:bg-white/[0.1]"
          >
            <span>Open GitHub Review</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        )}
      </div>

      {error ? (
        <div className="rounded-xl border border-red-500/25 bg-red-500/10 p-4 text-xs text-red-300">
          {error}
        </div>
      ) : (
        <FindingsPanel result={scan} />
      )}
    </div>
  );
}
