import type { SeverityLevel } from "@/types/api";

const SEVERITY_STYLES: Record<SeverityLevel, string> = {
  Critical: "border-red-500/25 bg-red-500/10 text-red-400",
  High: "border-orange-500/25 bg-orange-500/10 text-orange-300",
  Medium: "border-amber-500/25 bg-amber-500/10 text-amber-300",
  Low: "border-blue-500/25 bg-blue-500/10 text-blue-300",
  Info: "border-white/10 bg-white/[0.04] text-muted-foreground",
};

export function SeverityBadge({ severity }: { severity: SeverityLevel | null | undefined }) {
  if (!severity) {
    return (
      <span className="inline-flex items-center rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-xs font-medium text-muted-foreground">
        None
      </span>
    );
  }
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${SEVERITY_STYLES[severity]}`}
    >
      {severity}
    </span>
  );
}
