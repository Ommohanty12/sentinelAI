import Link from "next/link";
import { Sparkles } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-border bg-background">
      <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-6 py-8 text-xs text-muted-foreground sm:flex-row">
        <div className="flex items-center gap-2 text-foreground">
          <span className="flex h-6 w-6 items-center justify-center rounded-md border border-white/15 bg-white/[0.05] text-white">
            <Sparkles className="h-3 w-3" />
          </span>
          <span className="font-semibold text-white">SentinelAI</span>
          <span className="text-muted-foreground">· Automated GitHub PR Security</span>
        </div>
        <div className="flex flex-wrap items-center gap-6 font-medium">
          <Link href="/#features" className="transition hover:text-white">
            Capabilities
          </Link>
          <Link href="/docs#gemini-guide" className="transition hover:text-white">
            Gemini API Guide
          </Link>
          <Link href="/docs" className="transition hover:text-white">
            Documentation
          </Link>
          <Link href="/docs#privacy" className="transition hover:text-white">
            Privacy
          </Link>
          <Link href="/docs#terms" className="transition hover:text-white">
            Terms
          </Link>
        </div>
      </div>
    </footer>
  );
}
