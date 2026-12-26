import { AlertTriangle } from "lucide-react";

export function ErrorBanner({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <div className="flex items-center gap-2.5 rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-sm font-medium text-red-300">
      <AlertTriangle className="h-4 w-4 shrink-0 text-red-400" />
      <span>{message}</span>
    </div>
  );
}
