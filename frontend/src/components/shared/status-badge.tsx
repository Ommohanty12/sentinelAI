import type { ScanStatus } from "@/types/api";

const STATUS_STYLES: Record<ScanStatus, string> = {
  queued: "border-white/10 bg-white/[0.04] text-muted-foreground",
  processing: "border-blue-500/25 bg-blue-500/10 text-blue-300",
  completed: "border-emerald-500/25 bg-emerald-500/10 text-emerald-400",
  failed: "border-red-500/25 bg-red-500/10 text-red-400",
  partial: "border-amber-500/25 bg-amber-500/10 text-amber-300",
};

export function StatusBadge({ status }: { status: ScanStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${STATUS_STYLES[status]}`}
    >
      {status}
    </span>
  );
}
